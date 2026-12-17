#!/usr/bin/env python3
"""
Zero-Git GitHub Engine for AiSkillSet Hub.

Works with ZERO `git` installation using pure Python stdlib (`urllib`, `zipfile`,
`hashlib`, `json`, `shutil`). Provides:
- Hub configuration load/save (`config/hub_config.json`) with ETag HTTP caching
- Smart offline / unconfigured fallback to local `registry/catalog.json`
- Zero-Git package fetching from:
    1. GitHub repo root (`https://github.com/owner/repo`)
    2. GitHub subfolder (`https://github.com/owner/repo/tree/branch/sub/path`)
    3. Direct raw file (`https://raw.githubusercontent.com/.../SKILL.md` or `/blob/...`)
    4. Local `.zip` upload (with strict zip-slip and size bounds)
- Zero-Git Self-Update via GitHub Releases API with atomic backup + rollback
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import shutil
import socket
import sqlite3
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from installer_core import (
    get_brain_dir,
    read_json_safe,
    read_repo_version,
    timestamp_slug,
    update_installation,
    write_json_clean,
)

MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024        # 50 MB streaming download ceiling
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB safety ceiling
MAX_ZIP_FILE_COUNT = 2000                    # Max files extracted per archive
MAX_SINGLE_FILE_BYTES = 10 * 1024 * 1024     # 10 MB per extracted file
MAX_PATH_DEPTH = 16                          # Max nested folder depth
TRUSTED_GITHUB_TOKEN_HOSTS: Set[str] = {
    "api.github.com",
    "raw.githubusercontent.com",
    "codeload.github.com",
}
CORE_UPDATE_ENTRIES = (
    "VERSION",
    "AGENTS.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "pyproject.toml",
    "engram_cli.py",
    "engram_hub",
    "installer_core.py",
    "install.py",
    "update.py",
    "hub.py",
    "install.ps1",
    "install.sh",
    "requirements.txt",
    "README.md",
    "orchestrator",
    "profiles",
    "memory",
    "tools",
    "workflows",
    "registry",
    "docs",
    "hub",
)

_PACKAGE_ROOT = Path(__file__).resolve().parent.parent.parent


def _current_user_agent() -> str:
    return f"engram-hub/{read_repo_version(_PACKAGE_ROOT)}"

DEFAULT_HUB_CONFIG: Dict[str, Any] = {
    "github_repo": "ahmetyigitsarikaya/engram-hub",
    "branch": "main",
    "api_base": "https://api.github.com",
    "raw_base": "https://raw.githubusercontent.com",
    "github_token": "",
    "extra_registries": [],
}


def get_hub_config_path(repo_root: Path) -> Path:
    return repo_root / "config" / "hub_config.json"


def _get_secrets_path(home_dir: Optional[Path] = None) -> Path:
    return get_brain_dir(home_dir) / "secrets.json"


def _load_secrets(home_dir: Optional[Path] = None) -> Dict[str, Any]:
    p = _get_secrets_path(home_dir)
    return read_json_safe(p) if p.exists() else {}


def _save_secrets(secrets_data: Dict[str, Any], home_dir: Optional[Path] = None) -> None:
    p = _get_secrets_path(home_dir)
    write_json_clean(p, secrets_data, create_backup=False)
    if os.name != "nt":
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass


def load_hub_config(repo_root: Path, *, home_dir: Optional[Path] = None) -> Dict[str, Any]:
    cfg = dict(DEFAULT_HUB_CONFIG)
    p = get_hub_config_path(repo_root)
    if p.exists():
        stored = read_json_safe(p)
        legacy_token = str(stored.get("github_token") or "").strip()
        if legacy_token:
            # Auto-migrate legacy repo token to external user-only secrets file
            sec = _load_secrets(home_dir)
            if not sec.get("github_token"):
                sec["github_token"] = legacy_token
                _save_secrets(sec, home_dir)
            stored = dict(stored)
            stored.pop("github_token", None)
            write_json_clean(p, stored, create_backup=False)
        cfg.update(stored)
    sec = _load_secrets(home_dir)
    cfg["github_token"] = str(sec.get("github_token") or "")
    return cfg


def save_hub_config(repo_root: Path, updates: Dict[str, Any], *, home_dir: Optional[Path] = None) -> Dict[str, Any]:
    cfg = load_hub_config(repo_root, home_dir=home_dir)
    allowed = set(DEFAULT_HUB_CONFIG.keys())
    for k, v in updates.items():
        if k in allowed:
            cfg[k] = v

    # Never persist github_token inside tracked repo config/hub_config.json (SEC-02)
    token_val = str(cfg.get("github_token") or "").strip()
    if "github_token" in updates:
        sec = _load_secrets(home_dir)
        sec["github_token"] = token_val
        _save_secrets(sec, home_dir)

    repo_safe_cfg = {k: v for k, v in cfg.items() if k != "github_token"}
    write_json_clean(get_hub_config_path(repo_root), repo_safe_cfg, create_backup=False)
    cfg["github_token"] = token_val
    return cfg


def _get_cache_path(home_dir: Optional[Path] = None) -> Path:
    return get_brain_dir(home_dir) / "cache" / "http_cache.json"


def _load_http_cache(home_dir: Optional[Path] = None) -> Dict[str, Any]:
    p = _get_cache_path(home_dir)
    return read_json_safe(p) if p.exists() else {}


def _save_http_cache(cache: Dict[str, Any], home_dir: Optional[Path] = None) -> None:
    write_json_clean(_get_cache_path(home_dir), cache, create_backup=False)


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str.split("%", 1)[0])
    except ValueError:
        return True
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_remote_url(
    url: str,
    *,
    allow_local_hosts: Optional[Set[str]] = None,
    require_https: bool = True,
) -> str:
    """Strictly validate remote HTTP(S) URLs against SSRF, credentials-in-URL, and private IPs."""
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    allowed_local = {h.lower() for h in (allow_local_hosts or set())}
    is_explicit_local = host in allowed_local

    if parsed.username or parsed.password:
        raise ValueError("Credentials embedded in URL are not permitted.")
    if not host:
        raise ValueError(f"Invalid URL (missing hostname): {url}")
    if require_https and not is_explicit_local:
        if parsed.scheme != "https":
            raise ValueError(f"Only HTTPS URLs are permitted (got '{parsed.scheme}'): {url}")
    elif parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")

    if not is_explicit_local:
        # Block direct IP literals and resolved private/loopback/metadata addresses
        try:
            ipaddress.ip_address(host)
            if _is_forbidden_ip(host):
                raise ValueError(f"Blocked private/loopback/metadata IP destination: {host}")
        except ValueError as ip_exc:
            if "Blocked private" in str(ip_exc):
                raise
            try:
                infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
            except OSError as dns_exc:
                raise ValueError(f"Unable to resolve host '{host}': {dns_exc}") from dns_exc
            for info in infos:
                addr = info[4][0]
                if _is_forbidden_ip(addr):
                    raise ValueError(f"Blocked destination '{host}' resolving to private/internal IP {addr}")
    return url


def _configured_local_hosts(cfg: Optional[Dict[str, Any]]) -> Set[str]:
    hosts: Set[str] = set()
    if not cfg:
        return hosts
    for key in ("api_base", "raw_base"):
        val = str(cfg.get(key) or "")
        if val:
            h = (urllib.parse.urlparse(val).hostname or "").lower()
            if h in ("127.0.0.1", "localhost", "::1"):
                hosts.add(h)
    return hosts


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, *, token_hosts: Set[str], allow_local_hosts: Set[str]) -> None:
        self._token_hosts = token_hosts
        self._allow_local_hosts = allow_local_hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        validate_remote_url(resolved, allow_local_hosts=self._allow_local_hosts, require_https=True)
        new_req = super().redirect_request(req, fp, code, msg, headers, resolved)
        if new_req is not None:
            new_host = (urllib.parse.urlparse(resolved).hostname or "").lower()
            if new_host not in self._token_hosts:
                new_req.remove_header("Authorization")
                new_req.unredirected_hdrs.pop("Authorization", None)
        return new_req


def fetch_url_bytes(
    url: str,
    *,
    token: str = "",
    use_etag_cache: bool = False,
    home_dir: Optional[Path] = None,
    timeout: int = 20,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
    allow_local_hosts: Optional[Set[str]] = None,
    trusted_token_hosts: Optional[Set[str]] = None,
) -> Tuple[bytes, Dict[str, Any]]:
    """
    Fetch bytes from an HTTP(S) URL with strict SSRF validation, host-scoped
    GitHub Bearer token attachment, redirect credential stripping, streaming
    byte ceiling, and optional ETag cache.
    """
    local_hosts = set(allow_local_hosts or set())
    parsed_initial = urllib.parse.urlparse(url)
    host = (parsed_initial.hostname or "").lower()
    validate_remote_url(url, allow_local_hosts=local_hosts, require_https=True)

    token_hosts = set(TRUSTED_GITHUB_TOKEN_HOSTS)
    if trusted_token_hosts:
        token_hosts |= {h.lower() for h in trusted_token_hosts}

    headers = {
        "User-Agent": _current_user_agent(),
        "Accept": "application/vnd.github+json, application/octet-stream, */*",
    }
    # SEC-01: Attach GitHub Bearer token ONLY to explicitly trusted GitHub hosts
    if token.strip() and host in token_hosts:
        headers["Authorization"] = f"Bearer {token.strip()}"

    cache = _load_http_cache(home_dir) if use_etag_cache else {}
    cached_entry = cache.get(url) if use_etag_cache else None
    if cached_entry and cached_entry.get("etag"):
        headers["If-None-Match"] = cached_entry["etag"]

    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(
        _SafeRedirectHandler(token_hosts=token_hosts, allow_local_hosts=local_hosts)
    )
    try:
        with opener.open(req, timeout=timeout) as resp:
            cl = resp.headers.get("Content-Length")
            if cl and cl.isdigit() and int(cl) > max_bytes:
                raise ValueError(f"Remote response exceeds maximum allowed size ({max_bytes} bytes).")

            chunks: List[bytes] = []
            total = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"Remote response exceeded streaming size ceiling ({max_bytes} bytes).")
                chunks.append(chunk)
            data = b"".join(chunks)

            etag = resp.headers.get("ETag", "")
            meta = {"status": resp.status, "etag": etag, "from_cache": False}
            if use_etag_cache and etag and len(data) <= 2 * 1024 * 1024:
                try:
                    cache[url] = {"etag": etag, "body": data.decode("utf-8")}
                    _save_http_cache(cache, home_dir)
                except UnicodeDecodeError:
                    pass
            return data, meta
    except urllib.error.HTTPError as exc:
        if exc.code == 304 and cached_entry and "body" in cached_entry:
            return cached_entry["body"].encode("utf-8"), {
                "status": 304,
                "etag": cached_entry.get("etag", ""),
                "from_cache": True,
            }
        raise


def parse_version_tuple(v: str) -> Tuple[int, ...]:
    cleaned = v.strip().lstrip("vV")
    nums = [int(x) for x in re.findall(r"\d+", cleaned)]
    return tuple(nums) if nums else (0, 0, 0)


def is_newer_version(remote: str, local: str) -> bool:
    r = parse_version_tuple(remote)
    l = parse_version_tuple(local)
    max_len = max(len(r), len(l))
    r_pad = r + (0,) * (max_len - len(r))
    l_pad = l + (0,) * (max_len - len(l))
    return r_pad > l_pad


# ---------------------------------------------------------------------------
# Safe Zip Extraction (Zip-Slip & Size Bomb Guard)
# ---------------------------------------------------------------------------


def safe_extract_zip(
    zip_path: Path,
    dest_dir: Path,
    *,
    subpath: str = "",
    strip_top_dir: bool = True,
) -> List[str]:
    """
    Safely extract a zip archive (or only a specific subpath inside it) into dest_dir.
    Protects against zip-slip (`../`) and zip bombs.
    """
    dest_dir = dest_dir.resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    sub_norm = subpath.strip("/").replace("\\", "/")

    extracted: List[str] = []
    total_bytes = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = [info.filename for info in zf.infolist() if not info.is_dir()]
        top_prefix = ""
        if strip_top_dir and names:
            first_segments = {n.split("/", 1)[0] for n in names if "/" in n}
            if len(first_segments) == 1:
                top_prefix = next(iter(first_segments)) + "/"

        for info in zf.infolist():
            if info.is_dir():
                continue
            raw_name = info.filename.replace("\\", "/")
            if top_prefix and raw_name.startswith(top_prefix):
                rel = raw_name[len(top_prefix) :]
            else:
                rel = raw_name

            if sub_norm:
                if rel == sub_norm:
                    rel = Path(rel).name
                elif rel.startswith(sub_norm + "/"):
                    rel = rel[len(sub_norm) + 1 :]
                else:
                    continue

            rel_clean = rel.lstrip("/")
            if not rel_clean:
                continue

            if len(Path(rel_clean).parts) > MAX_PATH_DEPTH:
                raise ValueError(f"Archive path exceeds maximum nesting depth ({MAX_PATH_DEPTH}): {rel_clean}")
            if len(extracted) >= MAX_ZIP_FILE_COUNT:
                raise ValueError(f"Archive exceeds maximum safe file count ({MAX_ZIP_FILE_COUNT}).")
            if info.file_size > MAX_SINGLE_FILE_BYTES:
                raise ValueError(f"Single file exceeds maximum safe size (10 MB): {rel_clean}")

            target_path = (dest_dir / rel_clean).resolve()
            if not target_path.is_relative_to(dest_dir):
                raise ValueError(f"Zip-slip path traversal blocked: {info.filename}")

            total_bytes += info.file_size
            if total_bytes > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise ValueError("Archive exceeds maximum safe uncompressed size limit (100 MB).")

            target_path.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with zf.open(info, "r") as src, open(target_path, "wb") as dst:
                while True:
                    buf = src.read(65536)
                    if not buf:
                        break
                    written += len(buf)
                    if written > MAX_SINGLE_FILE_BYTES or (total_bytes - info.file_size + written) > MAX_ZIP_UNCOMPRESSED_BYTES:
                        raise ValueError("Archive decompressed size exceeded safe streaming limit.")
                    dst.write(buf)
            extracted.append(rel_clean)

    if not extracted:
        raise ValueError(
            f"No files found in archive" + (f" matching subpath '{sub_norm}'" if sub_norm else "")
        )
    return extracted


# ---------------------------------------------------------------------------
# Zero-Git GitHub URL Parser & Package Fetcher
# ---------------------------------------------------------------------------


def parse_github_url(url: str, *, default_branch: str = "main") -> Dict[str, Any]:
    """
    Parse GitHub repo root, subfolder (`/tree/<branch>/<subpath>`), blob, or raw URL.
    """
    u = url.strip().rstrip("/")
    parsed = urllib.parse.urlparse(u)
    host = parsed.netloc.lower()

    if host == "raw.githubusercontent.com":
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 4:
            raise ValueError(f"Invalid raw GitHub URL: {url}")
        return {
            "kind": "raw_file",
            "owner": parts[0],
            "repo": parts[1],
            "branch": parts[2],
            "subpath": "/".join(parts[3:]),
            "raw_url": u,
            "filename": parts[-1],
        }

    if host in ("github.com", "www.github.com"):
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 2:
            raise ValueError(f"Invalid GitHub repository URL: {url}")
        owner = parts[0]
        repo = parts[1].removesuffix(".git")
        if len(parts) >= 4 and parts[2] == "tree":
            branch = parts[3]
            subpath = "/".join(parts[4:])
            return {
                "kind": "repo_subpath" if subpath else "repo_root",
                "owner": owner,
                "repo": repo,
                "branch": branch,
                "subpath": subpath,
            }
        if len(parts) >= 5 and parts[2] == "blob":
            branch = parts[3]
            subpath = "/".join(parts[4:])
            return {
                "kind": "raw_file",
                "owner": owner,
                "repo": repo,
                "branch": branch,
                "subpath": subpath,
                "raw_url": f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{subpath}",
                "filename": parts[-1],
            }
        return {
            "kind": "repo_root",
            "owner": owner,
            "repo": repo,
            "branch": default_branch,
            "subpath": "",
        }

    # Direct non-GitHub raw file URL (e.g. local mock server or custom host)
    if parsed.path.lower().endswith((".md", ".py", ".json", ".yaml", ".yml")):
        return {
            "kind": "raw_file",
            "raw_url": u,
            "filename": Path(parsed.path).name or "SKILL.md",
            "subpath": "",
        }
    if parsed.path.lower().endswith(".zip"):
        return {"kind": "zip_url", "zip_url": u, "subpath": ""}

    raise ValueError(f"Unsupported source URL format: {url}")


def stage_package_from_url(
    url: str,
    staging_dir: Path,
    *,
    repo_root: Path,
    subpath_override: str = "",
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Download a package without `git` into `staging_dir` for security scanning & preview."""
    cfg = load_hub_config(repo_root, home_dir=home_dir)
    token = cfg.get("github_token", "")
    local_hosts = _configured_local_hosts(cfg)
    spec = parse_github_url(url, default_branch=cfg.get("branch", "main"))
    if subpath_override:
        spec["subpath"] = subpath_override

    staging_dir.mkdir(parents=True, exist_ok=True)

    if spec["kind"] == "raw_file":
        data, _meta = fetch_url_bytes(
            spec["raw_url"], token=token, home_dir=home_dir, allow_local_hosts=local_hosts
        )
        fname = spec.get("filename") or "SKILL.md"
        out_file = staging_dir / fname
        out_file.write_bytes(data)
        return {
            "source_kind": "raw_file",
            "files": [fname],
            "sha256": hashlib.sha256(data).hexdigest(),
            "spec": spec,
        }

    if spec["kind"] == "zip_url":
        zip_url = spec["zip_url"]
    else:
        api_base = cfg.get("api_base", "https://api.github.com").rstrip("/")
        zip_url = f"{api_base}/repos/{spec['owner']}/{spec['repo']}/zipball/{spec['branch']}"

    data, _meta = fetch_url_bytes(
        zip_url, token=token, home_dir=home_dir, timeout=45, allow_local_hosts=local_hosts
    )
    sha256 = hashlib.sha256(data).hexdigest()
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tf:
        tf.write(data)
        tmp_zip = Path(tf.name)
    try:
        extracted = safe_extract_zip(
            tmp_zip,
            staging_dir,
            subpath=spec.get("subpath", ""),
            strip_top_dir=True,
        )
    finally:
        tmp_zip.unlink(missing_ok=True)

    return {
        "source_kind": spec["kind"],
        "files": extracted,
        "sha256": sha256,
        "spec": spec,
    }


def stage_package_from_zip_bytes(
    zip_bytes: bytes,
    staging_dir: Path,
    *,
    subpath: str = "",
) -> Dict[str, Any]:
    """Extract an uploaded local `.zip` into `staging_dir` safely."""
    staging_dir.mkdir(parents=True, exist_ok=True)
    sha256 = hashlib.sha256(zip_bytes).hexdigest()
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tf:
        tf.write(zip_bytes)
        tmp_zip = Path(tf.name)
    try:
        extracted = safe_extract_zip(tmp_zip, staging_dir, subpath=subpath, strip_top_dir=True)
    finally:
        tmp_zip.unlink(missing_ok=True)
    return {
        "source_kind": "local_zip",
        "files": extracted,
        "sha256": sha256,
    }


# ---------------------------------------------------------------------------
# Zero-Git Self-Update via GitHub Releases (with Rollback)
# ---------------------------------------------------------------------------


def check_github_release(
    repo_root: Path,
    *,
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Check GitHub Releases API for a newer version; falls back gracefully offline."""
    cfg = load_hub_config(repo_root, home_dir=home_dir)
    local_hosts = _configured_local_hosts(cfg)
    local_version = read_repo_version(repo_root)
    gh_repo = (cfg.get("github_repo") or "").strip()

    if not gh_repo or gh_repo.startswith("OWNER/"):
        return {
            "configured": False,
            "offline": False,
            "local_version": local_version,
            "latest_version": local_version,
            "update_available": False,
            "changelog": "",
            "zipball_url": "",
            "release_url": "",
            "message": "GitHub repository is not configured yet (set `owner/repo` in Settings).",
        }

    api_base = cfg.get("api_base", "https://api.github.com").rstrip("/")
    url = f"{api_base}/repos/{gh_repo}/releases/latest"
    try:
        raw, meta = fetch_url_bytes(
            url,
            token=cfg.get("github_token", ""),
            use_etag_cache=True,
            home_dir=home_dir,
            timeout=15,
            allow_local_hosts=local_hosts,
        )
        rel = json.loads(raw.decode("utf-8"))
        tag = str(rel.get("tag_name") or rel.get("name") or local_version).lstrip("vV")
        return {
            "configured": True,
            "offline": False,
            "source": "release",
            "from_cache": meta.get("from_cache", False),
            "github_repo": gh_repo,
            "local_version": local_version,
            "latest_version": tag,
            "update_available": is_newer_version(tag, local_version),
            "changelog": rel.get("body") or "",
            "zipball_url": rel.get("zipball_url") or f"{api_base}/repos/{gh_repo}/zipball/{rel.get('tag_name', 'main')}",
            "release_url": rel.get("html_url") or f"https://github.com/{gh_repo}/releases",
            "published_at": rel.get("published_at") or "",
        }
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            # Fallback to GitHub Tags API when tags exist without a published Release object
            tags_url = f"{api_base}/repos/{gh_repo}/tags?per_page=10"
            try:
                t_raw, t_meta = fetch_url_bytes(
                    tags_url,
                    token=cfg.get("github_token", ""),
                    use_etag_cache=True,
                    home_dir=home_dir,
                    timeout=15,
                    allow_local_hosts=local_hosts,
                )
                tags = json.loads(t_raw.decode("utf-8"))
                if isinstance(tags, list) and tags:
                    best = max(
                        tags,
                        key=lambda item: parse_version_tuple(str(item.get("name") or "0.0.0")),
                    )
                    tag_raw = str(best.get("name") or local_version)
                    tag = tag_raw.lstrip("vV")
                    return {
                        "configured": True,
                        "offline": False,
                        "source": "tag",
                        "from_cache": t_meta.get("from_cache", False),
                        "github_repo": gh_repo,
                        "local_version": local_version,
                        "latest_version": tag,
                        "update_available": is_newer_version(tag, local_version),
                        "changelog": f"Detected from git tag `{tag_raw}` (no GitHub Release notes published yet).",
                        "zipball_url": best.get("zipball_url") or f"{api_base}/repos/{gh_repo}/zipball/{tag_raw}",
                        "release_url": f"https://github.com/{gh_repo}/releases/tag/{tag_raw}",
                        "published_at": "",
                    }
            except Exception:
                pass
        return {
            "configured": True,
            "offline": True,
            "github_repo": gh_repo,
            "local_version": local_version,
            "latest_version": local_version,
            "update_available": False,
            "changelog": "",
            "zipball_url": "",
            "release_url": "",
            "message": f"Offline or release unavailable ({exc}). Using local state.",
        }
    except Exception as exc:
        return {
            "configured": True,
            "offline": True,
            "github_repo": gh_repo,
            "local_version": local_version,
            "latest_version": local_version,
            "update_available": False,
            "changelog": "",
            "zipball_url": "",
            "release_url": "",
            "message": f"Offline or release unavailable ({exc}). Using local state.",
        }


def _copy_entry(src: Path, dst: Path) -> None:
    if src.is_dir():
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _snapshot_core(repo_root: Path, snapshot_dir: Path) -> None:
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    for name in CORE_UPDATE_ENTRIES:
        p = repo_root / name
        if p.exists():
            _copy_entry(p, snapshot_dir / name)
    # Also snapshot official skills (preserving any custom user skills outside snapshot)
    skills_dir = repo_root / "skills"
    if skills_dir.exists():
        _copy_entry(skills_dir, snapshot_dir / "skills")


def _restore_snapshot(snapshot_dir: Path, repo_root: Path) -> None:
    for item in snapshot_dir.iterdir():
        _copy_entry(item, repo_root / item.name)


def perform_self_update(
    repo_root: Path,
    *,
    zipball_url: Optional[str] = None,
    home_dir: Optional[Path] = None,
    dry_run: bool = False,
    _inject_failure_after_copy: bool = False,
) -> Dict[str, Any]:
    """
    Download a GitHub Release zipball (Zero-Git), verify integrity, snapshot brain.db
    + core files, apply update while preserving user config & external skills, and
    automatically rollback on any failure.
    """
    repo_root = repo_root.resolve()
    cfg = load_hub_config(repo_root, home_dir=home_dir)
    local_hosts = _configured_local_hosts(cfg)
    old_version = read_repo_version(repo_root)

    rel_info = None
    if not zipball_url:
        rel_info = check_github_release(repo_root, home_dir=home_dir)
        if not rel_info.get("configured") or rel_info.get("offline"):
            return {"ok": False, "error": rel_info.get("message", "Release unavailable"), "release": rel_info}
        zipball_url = rel_info["zipball_url"]

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "old_version": old_version,
            "target_version": rel_info["latest_version"] if rel_info else "custom",
            "zipball_url": zipball_url,
        }

    # 1. Download & verify zipball in temp directory
    data, _meta = fetch_url_bytes(
        zipball_url,
        token=cfg.get("github_token", ""),
        home_dir=home_dir,
        timeout=60,
        allow_local_hosts=local_hosts,
    )
    archive_sha256 = hashlib.sha256(data).hexdigest()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        zip_file = tmp_path / "release.zip"
        zip_file.write_bytes(data)
        extract_dir = tmp_path / "extracted"
        safe_extract_zip(zip_file, extract_dir, strip_top_dir=True)

        if not (extract_dir / "VERSION").exists():
            raise ValueError("Downloaded release archive is missing VERSION file; aborting update.")

        new_version = read_repo_version(extract_dir)

        # 2. Create full rollback snapshot + brain.db backup under ~/.agent-brain/backups/
        slug = timestamp_slug()
        backups_root = get_brain_dir(home_dir) / "backups"
        rollback_dir = backups_root / f"rollback-{old_version}-{slug}"
        _snapshot_core(repo_root, rollback_dir)

        brain_db = get_brain_dir(home_dir) / "brain.db"
        db_backup = None
        if brain_db.exists():
            db_backup = backups_root / f"brain.pre-self-update-{slug}.db"
            from memory.semantic_search import backup_sqlite_db, rotate_backups

            backup_sqlite_db(brain_db, db_backup)
            rotate_backups(backups_root, keep=10)

        # 3. Apply update atomically with automatic rollback on any error
        try:
            for name in CORE_UPDATE_ENTRIES:
                src = extract_dir / name
                if src.exists():
                    _copy_entry(src, repo_root / name)

            # Update official skills contained in the release WITHOUT deleting user's custom external skills
            rel_skills = extract_dir / "skills"
            if rel_skills.exists():
                (repo_root / "skills").mkdir(parents=True, exist_ok=True)
                for sk_dir in rel_skills.iterdir():
                    if sk_dir.is_dir():
                        _copy_entry(sk_dir, repo_root / "skills" / sk_dir.name)

            if _inject_failure_after_copy:
                raise RuntimeError("Simulated mid-update failure for rollback verification")

            # Verify updated VERSION matches archive
            if read_repo_version(repo_root) != new_version:
                raise RuntimeError("Post-update VERSION verification mismatch.")

            # Refresh Antigravity sync if previously installed
            sync_res = update_installation(repo_root, home_dir=home_dir)

            return {
                "ok": True,
                "old_version": old_version,
                "new_version": new_version,
                "archive_sha256": archive_sha256,
                "rollback_snapshot": str(rollback_dir),
                "db_backup": str(db_backup) if db_backup else None,
                "antigravity_sync": sync_res,
            }
        except Exception as exc:
            _restore_snapshot(rollback_dir, repo_root)
            return {
                "ok": False,
                "rolled_back": True,
                "restored_version": read_repo_version(repo_root),
                "rollback_snapshot": str(rollback_dir),
                "error": f"Update failed and was automatically rolled back: {exc}",
            }


def list_rollback_snapshots(home_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    backups_root = get_brain_dir(home_dir) / "backups"
    if not backups_root.exists():
        return []
    out: List[Dict[str, Any]] = []
    for p in sorted(backups_root.iterdir(), reverse=True):
        if p.is_dir() and p.name.startswith("rollback-"):
            ver = read_repo_version(p)
            out.append({"name": p.name, "path": str(p), "version": ver})
    return out


def rollback_from_snapshot(
    repo_root: Path,
    snapshot_name: str,
    *,
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    backups_root = (get_brain_dir(home_dir) / "backups").resolve()
    snap = (backups_root / snapshot_name).resolve()
    if not snap.is_relative_to(backups_root) or not snap.is_dir():
        raise ValueError(f"Invalid rollback snapshot: {snapshot_name}")
    _restore_snapshot(snap, repo_root.resolve())
    sync_res = update_installation(repo_root.resolve(), home_dir=home_dir)
    return {
        "ok": True,
        "restored_version": read_repo_version(repo_root.resolve()),
        "snapshot": snapshot_name,
        "antigravity_sync": sync_res,
    }

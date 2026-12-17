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
import http.client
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

from hub.backend.http_transport import (
    MAX_DOWNLOAD_BYTES,
    MAX_PATH_DEPTH,
    MAX_SINGLE_FILE_BYTES,
    MAX_ZIP_FILE_COUNT,
    MAX_ZIP_UNCOMPRESSED_BYTES,
    TRUSTED_GITHUB_TOKEN_HOSTS,
    _PinnedHTTPHandler,
    _PinnedHTTPSHandler,
    _SafeRedirectHandler,
    _configured_local_hosts,
    _get_cache_path,
    _is_forbidden_ip,
    _load_http_cache,
    _save_http_cache,
    fetch_url_bytes as _http_fetch_url_bytes,
    is_newer_version,
    parse_version_tuple,
    resolve_and_validate_url as _http_resolve_and_validate_url,
    safe_extract_zip,
    validate_remote_url as _http_validate_remote_url,
)

CORE_UPDATE_ENTRIES = (
    "VERSION",
    "AGENTS.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "pyproject.toml",
    "engram_cli.py",
    "engram_hub",
    "installer_adapters.py",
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


def resolve_and_validate_url(
    url: str,
    *,
    allow_local_hosts: Optional[Set[str]] = None,
    require_https: bool = True,
) -> Tuple[str, Optional[str]]:
    return _http_resolve_and_validate_url(
        url,
        allow_local_hosts=allow_local_hosts,
        require_https=require_https,
        getaddrinfo_fn=socket.getaddrinfo,
    )


def validate_remote_url(
    url: str,
    *,
    allow_local_hosts: Optional[Set[str]] = None,
    require_https: bool = True,
) -> str:
    return _http_validate_remote_url(
        url,
        allow_local_hosts=allow_local_hosts,
        require_https=require_https,
        getaddrinfo_fn=socket.getaddrinfo,
    )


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
    return _http_fetch_url_bytes(
        url,
        token=token,
        use_etag_cache=use_etag_cache,
        home_dir=home_dir,
        timeout=timeout,
        max_bytes=max_bytes,
        allow_local_hosts=allow_local_hosts,
        trusted_token_hosts=trusted_token_hosts,
        getaddrinfo_fn=socket.getaddrinfo,
        user_agent=_current_user_agent(),
    )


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


def _sync_official_skills(extract_dir: Path, repo_root: Path, new_version: str) -> None:
    rel_skills = extract_dir / "skills"
    if not rel_skills.exists():
        return
    skills_root = repo_root / "skills"
    skills_root.mkdir(parents=True, exist_ok=True)
    manifest_path = skills_root / ".engram_official_manifest.json"
    prev_official: Set[str] = set()
    if manifest_path.is_file():
        prev_data = read_json_safe(manifest_path)
        if isinstance(prev_data.get("skills"), list):
            prev_official = {str(x) for x in prev_data["skills"]}

    new_official: Set[str] = set()
    for sk_dir in sorted(rel_skills.iterdir()):
        if sk_dir.is_dir() and not sk_dir.name.startswith("community-"):
            _copy_entry(sk_dir, skills_root / sk_dir.name)
            new_official.add(sk_dir.name)

    for stale in sorted(prev_official - new_official):
        stale_dir = skills_root / stale
        if stale_dir.is_dir() and not stale.startswith("community-"):
            shutil.rmtree(stale_dir, ignore_errors=True)

    write_json_clean(manifest_path, {"version": new_version, "skills": sorted(new_official)}, create_backup=False)


def _create_pre_update_backups(
    repo_root: Path,
    old_version: str,
    home_dir: Optional[Path],
) -> Tuple[Path, Optional[Path]]:
    slug = timestamp_slug()
    backups_root = get_brain_dir(home_dir) / "backups"
    rollback_dir = backups_root / f"rollback-{old_version}-{slug}"
    _snapshot_core(repo_root, rollback_dir)

    brain_db = get_brain_dir(home_dir) / "brain.db"
    db_backup: Optional[Path] = None
    if brain_db.exists():
        from memory.semantic_search import backup_sqlite_db, rotate_backups

        db_backup = backups_root / f"brain.pre-self-update-{slug}.db"
        backup_sqlite_db(brain_db, db_backup)
        rotate_backups(backups_root, keep=10)
    return rollback_dir, db_backup


def _apply_extracted_update(
    extract_dir: Path,
    repo_root: Path,
    new_version: str,
    *,
    home_dir: Optional[Path],
    inject_failure: bool,
) -> Dict[str, Any]:
    for name in CORE_UPDATE_ENTRIES:
        src = extract_dir / name
        if src.exists():
            _copy_entry(src, repo_root / name)
    _sync_official_skills(extract_dir, repo_root, new_version)
    if inject_failure:
        raise RuntimeError("Simulated mid-update failure for rollback verification")
    if read_repo_version(repo_root) != new_version:
        raise RuntimeError("Post-update VERSION verification mismatch.")
    return update_installation(repo_root, home_dir=home_dir)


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

    data, _meta = fetch_url_bytes(
        zipball_url,
        token=cfg.get("github_token", ""),
        home_dir=home_dir,
        timeout=60,
        allow_local_hosts=_configured_local_hosts(cfg),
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
        rollback_dir, db_backup = _create_pre_update_backups(repo_root, old_version, home_dir)

        try:
            sync_res = _apply_extracted_update(
                extract_dir,
                repo_root,
                new_version,
                home_dir=home_dir,
                inject_failure=_inject_failure_after_copy,
            )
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

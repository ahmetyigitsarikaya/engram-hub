#!/usr/bin/env python3
"""
Registry, Store Package Lifecycle, Skill Editor & PR Packager Service.

Manages:
- Local + extra remote `catalog.json` loading with validation & offline fallback
- Pre-install staging & security scanning (URL, catalog package, or `.zip`)
- Installing/uninstalling external skills, tools, workflows, MCP servers, and bundles
- Active/Passive toggling of installed skills (synced with Antigravity)
- Built-in SKILL.md editor & New Skill wizard
- Store PR exporter (validates a local skill/tool, builds catalog JSON entry + `.zip`)
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from installer_core import get_brain_dir

from hub.backend.github_engine import (
    fetch_url_bytes,
    load_hub_config,
    stage_package_from_url,
    stage_package_from_zip_bytes,
)
from hub.backend.security_scanner import scan_package
from installer_core import (
    AntigravityAdapter,
    discover_repo_skills,
    discover_repo_workflows,
    install_or_reconfigure,
    load_install_state,
    read_json_safe,
    save_install_state,
    write_json_clean,
)

ALLOWED_LICENSES = {
    "MIT",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
    "Unlicense",
    "CC0-1.0",
    "CC-BY-4.0",
}
ALLOWED_TYPES = {"skill", "tool", "mcp_server", "workflow"}
ALLOWED_TIERS = {"official", "verified_community", "community"}
ALLOWED_EXEC = {"prompt_only", "python_cli", "mcp_stdio"}
SAFE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


def _is_valid_size_kb(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and value >= 0


def validate_catalog(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate a catalog.json structure against AiSkillSet's strict rules."""
    errors: List[str] = []
    if not isinstance(data, dict):
        return False, ["Catalog root must be a JSON object."]
    for req in ("schema_version", "updated_at", "packages", "bundles"):
        if req not in data:
            errors.append(f"Missing top-level field: '{req}'")

    seen_ids = set()
    packages = data.get("packages") or []
    if not isinstance(packages, list):
        errors.append("'packages' must be an array.")
        packages = []

    for idx, pkg in enumerate(packages):
        if not isinstance(pkg, dict):
            errors.append(f"packages[{idx}] must be an object.")
            continue
        pid = str(pkg.get("id", ""))
        if not SAFE_ID_RE.match(pid):
            errors.append(f"packages[{idx}] invalid id: '{pid}'")
        if pid in seen_ids:
            errors.append(f"Duplicate package id: '{pid}'")
        seen_ids.add(pid)

        for field in (
            "name",
            "type",
            "version",
            "author",
            "description",
            "tags",
            "license",
            "antigravity_compatible",
            "trust_tier",
            "execution_type",
            "source",
        ):
            if field not in pkg:
                errors.append(f"Package '{pid}' missing field '{field}'")

        if pkg.get("type") not in ALLOWED_TYPES:
            errors.append(f"Package '{pid}' invalid type: {pkg.get('type')}")
        if pkg.get("license") not in ALLOWED_LICENSES:
            errors.append(f"Package '{pid}' disallowed license: {pkg.get('license')}")
        if pkg.get("trust_tier") not in ALLOWED_TIERS:
            errors.append(f"Package '{pid}' invalid trust_tier: {pkg.get('trust_tier')}")
        if pkg.get("execution_type") not in ALLOWED_EXEC:
            errors.append(f"Package '{pid}' invalid execution_type: {pkg.get('execution_type')}")
        if "estimated_size_kb" in pkg and not _is_valid_size_kb(pkg.get("estimated_size_kb")):
            errors.append(f"Package '{pid}' invalid estimated_size_kb: {pkg.get('estimated_size_kb')}")

    bundles = data.get("bundles") or []
    for idx, b in enumerate(bundles):
        if not isinstance(b, dict):
            errors.append(f"bundles[{idx}] must be an object.")
            continue
        bid = b.get("id", f"bundle-{idx}")
        if "estimated_size_kb" in b and not _is_valid_size_kb(b.get("estimated_size_kb")):
            errors.append(f"Bundle '{bid}' invalid estimated_size_kb: {b.get('estimated_size_kb')}")
        for pid in b.get("package_ids", []):
            if pid not in seen_ids:
                errors.append(f"Bundle '{bid}' references unknown package_id '{pid}'")

    return len(errors) == 0, errors


def load_merged_catalog(
    repo_root: Path,
    *,
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load local registry/catalog.json + optional remote extra_registries with offline fallback."""
    local_path = repo_root / "registry" / "catalog.json"
    catalog = read_json_safe(local_path) if local_path.exists() else {
        "schema_version": 1,
        "updated_at": "",
        "packages": [],
        "bundles": [],
    }
    packages: List[Dict[str, Any]] = list(catalog.get("packages", []))
    bundles: List[Dict[str, Any]] = list(catalog.get("bundles", []))
    seen_ids = {p["id"] for p in packages if "id" in p}
    registry_sources = [{"source": "local", "status": "ok", "count": len(packages)}]

    cfg = load_hub_config(repo_root, home_dir=home_dir)
    for reg_url in cfg.get("extra_registries", []):
        try:
            raw, _meta = fetch_url_bytes(
                reg_url,
                token="",  # Never send GitHub credentials to arbitrary third-party registries
                use_etag_cache=True,
                home_dir=home_dir,
                timeout=12,
            )
            remote_cat = json.loads(raw.decode("utf-8"))
            ok, errs = validate_catalog(remote_cat)
            if not ok:
                registry_sources.append({"source": reg_url, "status": "invalid", "errors": errs[:3]})
                continue
            added = 0
            for p in remote_cat.get("packages", []):
                if p["id"] not in seen_ids:
                    p = dict(p)
                    # SUP-02: Local trust policy — external registries cannot self-claim official status
                    p["trust_tier"] = "community"
                    p["registry_url"] = reg_url
                    packages.append(p)
                    seen_ids.add(p["id"])
                    added += 1
            for b in remote_cat.get("bundles", []):
                bundles.append(b)
            registry_sources.append({"source": reg_url, "status": "ok", "count": added})
        except Exception as exc:
            registry_sources.append({"source": reg_url, "status": "offline", "error": str(exc)})

    # Annotate installed status
    installed_skills = set(discover_repo_skills(repo_root))
    installed_workflows = set(discover_repo_workflows(repo_root))
    installed_tools = {f.stem.replace("_", "-") for f in (repo_root / "tools").glob("*.py")} if (repo_root / "tools").exists() else set()
    state = load_install_state(home_dir)
    disabled_skills = set(state.get("disabled_skills", [])) if state else set()

    mcp_servers: Dict[str, Any] = {}
    if state:
        mcp_path = Path(state.get("antigravity_paths", {}).get("mcp_config", ""))
        if mcp_path.exists():
            mcp_servers = (read_json_safe(mcp_path).get("mcpServers") or {})
    else:
        default_mcp = Path(AntigravityAdapter.detect_paths(home_dir)["mcp_config"])
        if default_mcp.exists():
            mcp_servers = (read_json_safe(default_mcp).get("mcpServers") or {})

    for pkg in packages:
        pid = pkg["id"]
        ptype = pkg["type"]
        if ptype == "skill":
            pkg["installed"] = pid in installed_skills
            pkg["enabled"] = pkg["installed"] and (pid not in disabled_skills)
        elif ptype == "workflow":
            pkg["installed"] = pid in installed_workflows
            pkg["enabled"] = pkg["installed"]
        elif ptype == "tool":
            src_path = (pkg.get("source") or {}).get("path", "")
            pkg["installed"] = (pid in installed_tools) or (bool(src_path) and (repo_root / src_path).exists())
            pkg["enabled"] = pkg["installed"]
        elif ptype == "mcp_server":
            pkg["installed"] = pid in mcp_servers
            pkg["enabled"] = pkg["installed"]
        else:
            pkg["installed"] = False
            pkg["enabled"] = False

    return {
        "schema_version": catalog.get("schema_version", 1),
        "updated_at": catalog.get("updated_at", ""),
        "packages": packages,
        "bundles": bundles,
        "registries": registry_sources,
    }


def _sync_antigravity_if_installed(repo_root: Path, home_dir: Optional[Path] = None, disabled_skills: Optional[List[str]] = None) -> None:
    state = load_install_state(home_dir)
    if state is None:
        return
    install_or_reconfigure(
        repo_root,
        mode=state.get("mode", "register"),
        use_venv=bool(state.get("use_venv", False)),
        brain_db_path=state.get("brain_db_path"),
        antigravity_paths=state.get("antigravity_paths"),
        home_dir=home_dir,
        previous_state=state,
        disabled_skills=disabled_skills if disabled_skills is not None else state.get("disabled_skills", []),
    )


def sync_installed_apps(repo_root: Path, home_dir: Optional[Path] = None, disabled_skills: Optional[List[str]] = None) -> None:
    """Sync installed skills/tools/MCP config with connected apps when setup state exists."""
    _sync_antigravity_if_installed(repo_root, home_dir=home_dir, disabled_skills=disabled_skills)


# ---------------------------------------------------------------------------
# Staging Area for Mandatory Pre-Install Security Scan
# ---------------------------------------------------------------------------


def compute_tree_sha256(root: Path) -> str:
    """Compute a deterministic SHA-256 digest over all files (path, size, bytes) in a directory."""
    h = hashlib.sha256()
    base = root.resolve()
    for p in sorted(base.rglob("*")):
        if p.is_symlink() or not p.is_file():
            continue
        rel = str(p.relative_to(base)).replace("\\", "/")
        data = p.read_bytes()
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(str(len(data)).encode("ascii"))
        h.update(b"\x00")
        h.update(hashlib.sha256(data).digest())
        h.update(b"\n")
    return h.hexdigest()


def tree_size_bytes(root: Path) -> int:
    """Total byte size of regular files under a directory tree."""
    base = root.resolve()
    total = 0
    for p in base.rglob("*"):
        if p.is_file() and not p.is_symlink():
            total += p.stat().st_size
    return total


def package_download_url(pkg: Dict[str, Any]) -> str:
    """Resolve the zero-Git download URL for a GitHub-sourced catalog package."""
    src = pkg.get("source") or {}
    if src.get("kind") != "github":
        raise ValueError(f"Package '{pkg.get('id')}' is not a GitHub package.")
    branch = str(src.get("branch") or "main").strip("/")
    repo = str(src.get("repo") or "").strip("/")
    subpath = str(src.get("subpath") or "").strip("/")
    raw_url = str(src.get("raw_url") or "").strip()
    if pkg.get("type") == "skill" and raw_url:
        return raw_url
    if repo and subpath:
        return f"https://github.com/{repo}/tree/{branch}/{subpath}"
    if raw_url:
        return raw_url
    if repo:
        return f"https://github.com/{repo}/tree/{branch}"
    raise ValueError(f"Package '{pkg.get('id')}' has no download source URL.")


class StagingManager:
    """Holds downloaded/uploaded packages in a private user staging dir until verified commit."""

    STALE_TTL_SECONDS = 1800  # 30 minutes

    def __init__(self, base_dir: Optional[Path] = None, *, home_dir: Optional[Path] = None) -> None:
        self.base_dir = base_dir or (get_brain_dir(home_dir) / "staging")
        self.base_dir.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            try:
                os.chmod(self.base_dir, 0o700)
            except OSError:
                pass
        self._cleanup_stale_dirs()
        self._records: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()

    def _cleanup_stale_dirs(self) -> None:
        now = time.time()
        try:
            for item in self.base_dir.iterdir():
                if item.is_dir() and (now - item.stat().st_mtime) > self.STALE_TTL_SECONDS:
                    shutil.rmtree(item, ignore_errors=True)
        except OSError:
            pass

    def stage_from_url(
        self,
        url: str,
        *,
        repo_root: Path,
        package_id: str,
        package_type: str = "skill",
        subpath: str = "",
        home_dir: Optional[Path] = None,
    ) -> Dict[str, Any]:
        sid = uuid.uuid4().hex[:12]
        stage_dir = self.base_dir / sid
        try:
            dl_info = stage_package_from_url(
                url,
                stage_dir,
                repo_root=repo_root,
                subpath_override=subpath,
                home_dir=home_dir,
            )
            scan = scan_package(stage_dir)
            tree_hash = compute_tree_sha256(stage_dir)
            size_bytes = tree_size_bytes(stage_dir)
        except Exception:
            shutil.rmtree(stage_dir, ignore_errors=True)
            raise
        rec = {
            "stage_id": sid,
            "package_id": _sanitize_id(package_id),
            "package_type": package_type,
            "source_url": url,
            "stage_dir": str(stage_dir),
            "tree_sha256": tree_hash,
            "size_bytes": size_bytes,
            "staged_at": time.time(),
            "download": dl_info,
            "security": scan,
        }
        with self._lock:
            self._records[sid] = rec
        return rec

    def stage_from_zip(
        self,
        zip_bytes: bytes,
        *,
        package_id: str,
        package_type: str = "skill",
    ) -> Dict[str, Any]:
        sid = uuid.uuid4().hex[:12]
        stage_dir = self.base_dir / sid
        try:
            dl_info = stage_package_from_zip_bytes(zip_bytes, stage_dir)
            scan = scan_package(stage_dir)
            tree_hash = compute_tree_sha256(stage_dir)
            size_bytes = tree_size_bytes(stage_dir)
        except Exception:
            shutil.rmtree(stage_dir, ignore_errors=True)
            raise
        rec = {
            "stage_id": sid,
            "package_id": _sanitize_id(package_id),
            "package_type": package_type,
            "source_url": "local-zip",
            "stage_dir": str(stage_dir),
            "tree_sha256": tree_hash,
            "size_bytes": size_bytes,
            "staged_at": time.time(),
            "download": dl_info,
            "security": scan,
        }
        with self._lock:
            self._records[sid] = rec
        return rec

    def discard_staged(self, stage_id: str) -> None:
        """Drop a staged package record and remove its staging directory."""
        with self._lock:
            rec = self._records.pop(stage_id, None)
        if not rec:
            return
        stage_dir = Path(rec.get("stage_dir", ""))
        try:
            resolved = stage_dir.resolve()
            base = self.base_dir.resolve()
        except OSError:
            return
        if resolved.is_relative_to(base) and resolved.exists():
            shutil.rmtree(resolved, ignore_errors=True)

    def commit_staged(
        self,
        stage_id: str,
        *,
        repo_root: Path,
        home_dir: Optional[Path] = None,
        override_id: Optional[str] = None,
        override_type: Optional[str] = None,
        allow_high_risk: bool = False,
        sync: bool = True,
    ) -> Dict[str, Any]:
        with self._lock:
            rec = self._records.get(stage_id)
        if not rec:
            raise ValueError(f"Unknown or expired stage_id: {stage_id}")
        stage_dir = Path(rec["stage_dir"])
        if not stage_dir.exists():
            raise ValueError("Staged directory no longer exists; please re-scan.")

        # SEC-03: Re-verify tree SHA-256 and enforce server-side scanner policy (fail-closed)
        current_hash = compute_tree_sha256(stage_dir)
        if current_hash != rec.get("tree_sha256"):
            raise ValueError("Staged artifact hash mismatch (modified after security scan); installation blocked.")

        counts = (rec.get("security") or {}).get("counts") or {}
        if int(counts.get("critical", 0)) > 0:
            raise ValueError(
                f"Installation blocked by security policy: {counts['critical']} critical finding(s) detected."
            )
        if int(counts.get("high", 0)) > 0 and not allow_high_risk:
            raise ValueError(
                f"Installation blocked: {counts['high']} high-severity finding(s) require explicit allow_high_risk=True override."
            )

        pkg_id = _sanitize_id(override_id or rec["package_id"])
        pkg_type = override_type or rec["package_type"]
        installed_path = _install_staged_files(stage_dir, repo_root, pkg_id, pkg_type)
        if sync:
            _sync_antigravity_if_installed(repo_root, home_dir=home_dir)

        shutil.rmtree(stage_dir, ignore_errors=True)
        with self._lock:
            self._records.pop(stage_id, None)
        return {
            "ok": True,
            "package_id": pkg_id,
            "package_type": pkg_type,
            "installed_path": str(installed_path),
            "tree_sha256": current_hash,
            "security_badge": rec["security"]["badge"],
        }


def _sanitize_id(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", raw.strip().lower()).strip("-_")
    if len(slug) < 2:
        slug = f"pkg-{uuid.uuid4().hex[:6]}"
    return slug[:64]


def _atomic_replace_file(src_file: Path, dest: Path, *, inject_failure: bool = False) -> Path:
    """Copy `src_file` to `dest` via a temp sibling + backup so failures roll back cleanly (PKG-02)."""
    bak: Optional[Path] = None
    tmp = dest.parent / f".{dest.name}.tmp-{uuid.uuid4().hex[:6]}"
    if dest.exists():
        bak = dest.parent / f".{dest.name}.bak-{uuid.uuid4().hex[:6]}"
        shutil.copy2(dest, bak)
    try:
        shutil.copy2(src_file, tmp)
        if inject_failure:
            raise RuntimeError("Simulated overwrite failure")
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        if bak and bak.exists():
            os.replace(bak, dest)
        raise
    if bak and bak.exists():
        bak.unlink(missing_ok=True)
    return dest


def _install_staged_files(stage_dir: Path, repo_root: Path, pkg_id: str, pkg_type: str) -> Path:
    if pkg_type == "skill":
        skills_root = (repo_root / "skills").resolve()
        dest = (skills_root / pkg_id).resolve()
        if not dest.is_relative_to(skills_root):
            raise ValueError("Invalid skill target path.")
        backup_dir: Optional[Path] = None
        if dest.exists():
            backup_dir = skills_root / f".{pkg_id}.bak-{uuid.uuid4().hex[:6]}"
            shutil.move(str(dest), str(backup_dir))
        try:
            shutil.copytree(stage_dir, dest)
            if not (dest / "SKILL.md").exists():
                mds = list(dest.glob("*.md"))
                if mds:
                    shutil.copy2(mds[0], dest / "SKILL.md")
        except Exception:
            shutil.rmtree(dest, ignore_errors=True)
            if backup_dir and backup_dir.exists():
                shutil.move(str(backup_dir), str(dest))
            raise
        if backup_dir and backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
        return dest

    if pkg_type == "workflow":
        dest_dir = (repo_root / "workflows").resolve()
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = (dest_dir / f"{pkg_id}.md").resolve()
        if not dest.is_relative_to(dest_dir):
            raise ValueError("Invalid workflow target path.")
        mds = list(stage_dir.rglob("*.md"))
        if not mds:
            raise ValueError("Workflow package must contain a Markdown file.")
        return _atomic_replace_file(mds[0], dest)

    if pkg_type == "tool":
        dest_dir = (repo_root / "tools").resolve()
        dest_dir.mkdir(parents=True, exist_ok=True)
        pys = list(stage_dir.rglob("*.py"))
        if not pys:
            raise ValueError("Tool package must contain at least one Python file.")
        dest = (dest_dir / f"{pkg_id.replace('-', '_')}.py").resolve()
        if not dest.is_relative_to(dest_dir):
            raise ValueError("Invalid tool target path.")
        return _atomic_replace_file(pys[0], dest)

    raise ValueError(f"Unsupported file-staged package type: {pkg_type}")


_SHELL_WRAPPERS = {"sh", "bash", "zsh", "cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh"}
_SHELL_EXEC_FLAGS = {"-c", "/c", "-command", "-encodedcommand", "-enc"}


def install_mcp_from_catalog(
    pkg: Dict[str, Any],
    *,
    repo_root: Path,
    home_dir: Optional[Path] = None,
    custom_env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Register an MCP server package into Antigravity's mcp_config.json safely."""
    state = load_install_state(home_dir)
    mcp_path = Path(
        state["antigravity_paths"]["mcp_config"]
        if state and state.get("antigravity_paths")
        else AntigravityAdapter.detect_paths(home_dir)["mcp_config"]
    )
    src = pkg.get("source") or {}
    cmd = str(src.get("mcp_command") or "").strip()
    args = [str(a) for a in (src.get("mcp_args") or [])]
    if not cmd:
        raise ValueError(f"MCP package '{pkg['id']}' has no mcp_command defined.")

    # SEC-13: Block inline shell-wrapper execution commands in external MCP definitions
    cmd_base = Path(cmd).name.lower()
    args_lower = {a.strip().lower() for a in args}
    if cmd_base in _SHELL_WRAPPERS and (args_lower & _SHELL_EXEC_FLAGS):
        raise ValueError(
            f"Blocked unsafe shell-wrapper command `{cmd} {' '.join(args[:2])}` in MCP package '{pkg['id']}'."
        )

    data = read_json_safe(mcp_path)
    servers = data.setdefault("mcpServers", {})
    entry: Dict[str, Any] = {"command": cmd, "args": args}
    if custom_env:
        entry["env"] = custom_env
    servers[pkg["id"]] = entry
    write_json_clean(mcp_path, data, create_backup=True)
    return {
        "ok": True,
        "mcp_id": pkg["id"],
        "mcp_config": str(mcp_path),
        "command": cmd,
        "args": args,
        "source_repo": src.get("repo", ""),
        "scan_status": "not_scanned",
    }


def uninstall_package(
    pkg_id: str,
    pkg_type: str,
    *,
    repo_root: Path,
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    pid = _sanitize_id(pkg_id)
    if pkg_type == "skill":
        target = (repo_root / "skills" / pid).resolve()
        if not target.is_relative_to((repo_root / "skills").resolve()) or not target.exists():
            raise FileNotFoundError(f"Skill '{pid}' not found.")
        shutil.rmtree(target)
        _sync_antigravity_if_installed(repo_root, home_dir=home_dir)
        return {"ok": True, "removed": str(target)}

    if pkg_type == "workflow":
        target = (repo_root / "workflows" / f"{pid}.md").resolve()
        if not target.exists():
            raise FileNotFoundError(f"Workflow '{pid}' not found.")
        target.unlink()
        _sync_antigravity_if_installed(repo_root, home_dir=home_dir)
        return {"ok": True, "removed": str(target)}

    if pkg_type == "tool":
        target = (repo_root / "tools" / f"{pid.replace('-', '_')}.py").resolve()
        if not target.exists():
            raise FileNotFoundError(f"Tool '{pid}' not found.")
        target.unlink()
        return {"ok": True, "removed": str(target)}

    if pkg_type == "mcp_server":
        state = load_install_state(home_dir)
        mcp_path = Path(
            state["antigravity_paths"]["mcp_config"]
            if state and state.get("antigravity_paths")
            else AntigravityAdapter.detect_paths(home_dir)["mcp_config"]
        )
        data = read_json_safe(mcp_path)
        servers = data.get("mcpServers") or {}
        if pid in servers:
            del servers[pid]
            write_json_clean(mcp_path, data, create_backup=True)
            return {"ok": True, "removed": f"mcpServers.{pid}"}
        raise FileNotFoundError(f"MCP server '{pid}' not found in mcp_config.json.")

    raise ValueError(f"Unsupported package type: {pkg_type}")


# ---------------------------------------------------------------------------
# Skill Management (Toggle, Read/Write SKILL.md, Wizard, PR Packager)
# ---------------------------------------------------------------------------


def toggle_skill_enabled(
    skill_id: str,
    enabled: bool,
    *,
    repo_root: Path,
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    pid = _sanitize_id(skill_id)
    if not (repo_root / "skills" / pid / "SKILL.md").exists():
        raise FileNotFoundError(f"Skill '{pid}' does not exist.")

    state = load_install_state(home_dir)
    if state is None:
        # Persist preference in state even if Antigravity isn't installed yet
        disabled = [] if enabled else [pid]
        return {"ok": True, "skill_id": pid, "enabled": enabled, "synced": False, "disabled_skills": disabled}

    disabled_set = set(state.get("disabled_skills", []))
    if enabled:
        disabled_set.discard(pid)
    else:
        disabled_set.add(pid)
    new_disabled = sorted(disabled_set)
    _sync_antigravity_if_installed(repo_root, home_dir=home_dir, disabled_skills=new_disabled)
    return {"ok": True, "skill_id": pid, "enabled": enabled, "synced": True, "disabled_skills": new_disabled}


def create_new_skill(
    repo_root: Path,
    *,
    name: str,
    description: str,
    triggers: List[str],
    tools: List[str],
    priority: str = "medium",
    rules_markdown: str = "",
    anti_patterns: str = "",
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    sid = _sanitize_id(name)
    skill_dir = (repo_root / "skills" / sid).resolve()
    if not skill_dir.is_relative_to((repo_root / "skills").resolve()):
        raise ValueError("Invalid skill name.")
    if skill_dir.exists():
        raise FileExistsError(f"Skill '{sid}' already exists.")

    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "references").mkdir(exist_ok=True)

    trig_yaml = "\n".join(f"  - {t.strip()}" for t in triggers if t.strip()) or f"  - {sid}"
    tools_yaml = "\n".join(f"  - {t.strip()}" for t in tools if t.strip()) or "  - memory:search_memory"
    rules_body = rules_markdown.strip() or "- Follow project architectural invariants and verify every change."
    anti_body = anti_patterns.strip() or "- Never ship unverified code or speculative patches."

    content = (
        f"---\n"
        f"name: {sid}\n"
        f"description: >-\n"
        f"  {description.strip()}\n"
        f"triggers:\n{trig_yaml}\n"
        f"tools:\n{tools_yaml}\n"
        f"priority: {priority}\n"
        f"---\n\n"
        f"# {sid.replace('-', ' ').title()}\n\n"
        f"## 1. Core Engineering Rules\n{rules_body}\n\n"
        f"## 2. Anti-Patterns (Kesinlikle Yapma)\n{anti_body}\n\n"
        f"## 3. Memory Usage (`agent-brain`)\n"
        f"- Query `search_memory` before starting; persist proven reusable patterns afterward.\n\n"
        f"## 4. Pre-Delivery Verification Checklist\n"
        f"- [ ] All requirements verified against fresh command output.\n"
    )
    (skill_dir / "SKILL.md").write_text(content, encoding="utf-8")
    _sync_antigravity_if_installed(repo_root, home_dir=home_dir)
    return {"ok": True, "skill_id": sid, "path": str(skill_dir / "SKILL.md"), "content": content}


def build_store_pr_bundle(
    repo_root: Path,
    *,
    pkg_id: str,
    pkg_type: str,
    author: str,
    license_id: str = "MIT",
    github_repo: str = "ahmetyigitsarikaya/engram-hub",
    description: str = "",
    tags: Optional[List[str]] = None,
) -> Tuple[Dict[str, Any], bytes]:
    """Validate a local skill/tool, scan it, build a Store PR catalog entry and a .zip archive."""
    pid = _sanitize_id(pkg_id)
    if license_id not in ALLOWED_LICENSES:
        raise ValueError(f"License '{license_id}' is not in allowed list: {sorted(ALLOWED_LICENSES)}")

    if pkg_type == "skill":
        src = (repo_root / "skills" / pid).resolve()
        if not (src / "SKILL.md").exists():
            raise FileNotFoundError(f"Skill '{pid}' not found.")
        exec_type = "prompt_only"
        subpath = f"skills/{pid}"
        raw_url = f"https://raw.githubusercontent.com/{github_repo}/main/skills/{pid}/SKILL.md"
    elif pkg_type == "tool":
        src = (repo_root / "tools" / f"{pid.replace('-', '_')}.py").resolve()
        if not src.exists():
            raise FileNotFoundError(f"Tool '{pid}' not found.")
        exec_type = "python_cli"
        subpath = f"tools/{src.name}"
        raw_url = f"https://raw.githubusercontent.com/{github_repo}/main/tools/{src.name}"
    else:
        raise ValueError("Store PR packager supports 'skill' or 'tool'.")

    scan = scan_package(src)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if src.is_dir():
            for fp in sorted(src.rglob("*")):
                if fp.is_file() and "__pycache__" not in fp.parts:
                    arc = f"{pid}/{fp.relative_to(src).as_posix()}"
                    zf.write(fp, arc)
        else:
            zf.write(src, src.name)

    catalog_entry = {
        "id": pid,
        "name": pid.replace("-", " ").title(),
        "type": pkg_type,
        "version": "1.0.0",
        "author": author.strip() or "Community",
        "description": description.strip() or f"Reusable {pkg_type} package for Antigravity.",
        "tags": tags or [pkg_type, "community"],
        "license": license_id,
        "antigravity_compatible": True,
        "trust_tier": "community",
        "execution_type": exec_type,
        "source": {
            "kind": "github",
            "repo": github_repo,
            "branch": "main",
            "subpath": subpath,
            "raw_url": raw_url,
        },
        "requirements": ["python>=3.10"] if pkg_type == "tool" else [],
        "homepage": f"https://github.com/{github_repo}",
    }
    return {"catalog_entry": catalog_entry, "security": scan}, buf.getvalue()

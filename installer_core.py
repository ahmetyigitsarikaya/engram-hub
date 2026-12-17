#!/usr/bin/env python3
"""
AiSkillSet Core Installer, Updater, Doctor & Uninstaller Engine (Pure Python stdlib).

Zero external dependencies. Designed around a clean IDE adapter seam (currently
implementing Antigravity) with persistent state stored outside the repo at
`~/.agent-brain/install_state.json`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

STATE_SCHEMA_VERSION = 1
MARKER_START = "<!-- AISKILLSET:START -->"
MARKER_END = "<!-- AISKILLSET:END -->"
UTF8_BOM = b"\xef\xbb\xbf"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def timestamp_slug() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


class Ansi:
    """Safe ANSI color helper that degrades cleanly to plain text when unsupported."""

    def __init__(self, enabled: Optional[bool] = None) -> None:
        if enabled is None:
            enabled = self._detect_support()
        self.enabled = enabled

    @staticmethod
    def _detect_support() -> bool:
        if os.environ.get("NO_COLOR"):
            return False
        if not sys.stdout.isatty():
            return False
        if os.name == "nt":
            try:
                import ctypes

                kernel32 = ctypes.windll.kernel32
                handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
                mode = ctypes.c_uint32()
                if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                    # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
                    if kernel32.SetConsoleMode(handle, mode.value | 0x0004):
                        return True
            except Exception:
                pass
            return bool(os.environ.get("WT_SESSION") or os.environ.get("ANSICON") or os.environ.get("TERM_PROGRAM"))
        return True

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bold(self, text: str) -> str:
        return self._wrap("1", text)

    def cyan(self, text: str) -> str:
        return self._wrap("36", text)

    def green(self, text: str) -> str:
        return self._wrap("32", text)

    def yellow(self, text: str) -> str:
        return self._wrap("33", text)

    def red(self, text: str) -> str:
        return self._wrap("31", text)

    def dim(self, text: str) -> str:
        return self._wrap("2", text)


# ---------------------------------------------------------------------------
# Path & File Safety Utilities
# ---------------------------------------------------------------------------


def get_home_dir(home_dir: Optional[Path] = None) -> Path:
    return Path(home_dir).expanduser().resolve() if home_dir is not None else Path.home().resolve()


def get_brain_dir(home_dir: Optional[Path] = None) -> Path:
    return get_home_dir(home_dir) / ".agent-brain"


def get_state_path(home_dir: Optional[Path] = None) -> Path:
    return get_brain_dir(home_dir) / "install_state.json"


def read_repo_version(repo_root: Path) -> str:
    vf = repo_root / "VERSION"
    if vf.exists():
        return vf.read_text(encoding="utf-8").strip() or "0.0.0"
    return "0.0.0"


def has_utf8_bom(path: Path) -> bool:
    if not path.exists() or not path.is_file():
        return False
    return path.read_bytes().startswith(UTF8_BOM)


def read_json_safe(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8-sig").strip()
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}, got {type(data).__name__}")
    return data


def backup_file(path: Path) -> Optional[Path]:
    """Create a timestamped .bak copy before modifying an existing file."""
    if not path.exists() or not path.is_file():
        return None
    bak = path.with_name(f"{path.name}.{timestamp_slug()}.bak")
    counter = 1
    while bak.exists():
        bak = path.with_name(f"{path.name}.{timestamp_slug()}-{counter}.bak")
        counter += 1
    shutil.copy2(path, bak)
    return bak


def write_json_clean(path: Path, data: Dict[str, Any], *, create_backup: bool = True) -> Optional[Path]:
    """Write BOM-free, indented UTF-8 JSON with optional timestamped backup."""
    path.parent.mkdir(parents=True, exist_ok=True)
    bak = backup_file(path) if create_backup else None
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")
    return bak


def test_symlink_support(target_dir: Path) -> Tuple[bool, str]:
    """Verify whether the current OS/user can create directory symlinks."""
    target_dir.mkdir(parents=True, exist_ok=True)
    probe_src = target_dir / f".aiskillset_sym_src_{os.getpid()}"
    probe_dst = target_dir / f".aiskillset_sym_dst_{os.getpid()}"
    try:
        probe_src.mkdir(exist_ok=True)
        if probe_dst.exists() or probe_dst.is_symlink():
            probe_dst.unlink()
        os.symlink(probe_src, probe_dst, target_is_directory=True)
        return True, "Symlink creation supported."
    except OSError as exc:
        return False, f"Symlink privilege unavailable ({exc})."
    finally:
        for p in (probe_dst, probe_src):
            try:
                if p.is_symlink() or p.is_file():
                    p.unlink()
                elif p.is_dir():
                    p.rmdir()
            except OSError:
                pass


def normalize_posix_path(path: Path | str) -> str:
    return str(Path(path).resolve()).replace("\\", "/")


# ---------------------------------------------------------------------------
# Marked Global Rules Block Helpers
# ---------------------------------------------------------------------------


def build_global_rules_block(repo_root: Path, version: str) -> str:
    """Build the lean global rules block injected into Antigravity's GEMINI.md."""
    agents_md = repo_root / "AGENTS.md"
    body = agents_md.read_text(encoding="utf-8").strip() if agents_md.exists() else ""
    # Strip optional YAML frontmatter from AGENTS.md when embedding inside GEMINI.md
    body = re.sub(r"^---\s*\n.*?\n---\s*\n", "", body, count=1, flags=re.DOTALL).strip()
    repo_posix = normalize_posix_path(repo_root)
    header = (
        f"{MARKER_START}\n"
        f"<!-- version: {version} | repo_root: {repo_posix} -->\n\n"
    )
    footer = f"\n\n<!-- Managed by AiSkillSet (v{version}). Do not edit inside markers. -->\n{MARKER_END}"
    return header + body + footer


def inject_marked_block(existing_text: str, new_block: str) -> str:
    """Replace existing AISKILLSET marker block or append cleanly without touching user content."""
    pattern = re.compile(
        re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END),
        re.DOTALL,
    )
    if pattern.search(existing_text):
        updated = pattern.sub(lambda _m: new_block, existing_text, count=1)
        return updated.rstrip() + "\n"
    if not existing_text.strip():
        return new_block + "\n"
    return existing_text.rstrip() + "\n\n" + new_block + "\n"


def remove_marked_block(existing_text: str) -> Tuple[str, bool]:
    """Remove only the AISKILLSET marker block, leaving all user rules untouched."""
    pattern = re.compile(
        r"\n*" + re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END) + r"\n*",
        re.DOTALL,
    )
    if not pattern.search(existing_text):
        return existing_text, False
    cleaned = pattern.sub("\n\n", existing_text, count=1).strip()
    return (cleaned + "\n") if cleaned else "", True


# ---------------------------------------------------------------------------
# Antigravity Adapter (Extensible Seam for Future IDE Adapters)
# ---------------------------------------------------------------------------


class AntigravityAdapter:
    """Path discovery and configuration layout for Google Antigravity."""

    ide_name = "antigravity"

    @staticmethod
    def detect_paths(home_dir: Optional[Path] = None) -> Dict[str, str]:
        home = get_home_dir(home_dir)
        gemini_root = home / ".gemini"
        config_dir = gemini_root / "config"
        skills_dir = config_dir / "skills"
        skills_json = config_dir / "skills.json"
        mcp_config = config_dir / "mcp_config.json"

        # Prefer ~/.gemini/config/GEMINI.md (Antigravity global config root),
        # honoring ~/.gemini/GEMINI.md if user already created it there instead.
        config_gemini_md = config_dir / "GEMINI.md"
        root_gemini_md = gemini_root / "GEMINI.md"
        if not config_gemini_md.exists() and root_gemini_md.exists():
            global_rules = root_gemini_md
        else:
            global_rules = config_gemini_md

        return {
            "config_dir": str(config_dir),
            "skills_dir": str(skills_dir),
            "skills_json": str(skills_json),
            "workflows_dir": str(skills_dir),
            "global_rules": str(global_rules),
            "mcp_config": str(mcp_config),
        }


# ---------------------------------------------------------------------------
# Discovery of Skills & Workflows in Repo
# ---------------------------------------------------------------------------


def discover_profiles(repo_root: Path) -> Dict[str, Dict[str, Any]]:
    pdir = repo_root / "profiles"
    found: Dict[str, Dict[str, Any]] = {}
    if not pdir.exists():
        return found
    for f in sorted(pdir.glob("*.json")):
        try:
            data = read_json_safe(f)
            name = str(data.get("name") or f.stem)
            found[name] = data
        except Exception:
            continue
    return found


def resolve_profile_disabled_skills(repo_root: Path, profile_name: str) -> List[str]:
    profiles = discover_profiles(repo_root)
    if profile_name not in profiles:
        raise ValueError(
            f"Unknown profile '{profile_name}'. Available: {', '.join(sorted(profiles.keys()))}"
        )
    all_skills = discover_repo_skills(repo_root)
    prof_skills = profiles[profile_name].get("skills", ["*"])
    if "*" in prof_skills:
        return []
    allowed = set(prof_skills)
    return sorted(s for s in all_skills if s not in allowed)


def discover_repo_skills(repo_root: Path) -> List[str]:
    skills_dir = repo_root / "skills"
    if not skills_dir.exists():
        return []
    return sorted(
        d.name for d in skills_dir.iterdir() if d.is_dir() and (d / "SKILL.md").exists()
    )


def discover_repo_workflows(repo_root: Path) -> List[str]:
    wf_dir = repo_root / "workflows"
    if not wf_dir.exists():
        return []
    return sorted(f.stem for f in wf_dir.glob("*.md") if f.is_file())


# ---------------------------------------------------------------------------
# State Load / Save
# ---------------------------------------------------------------------------


def load_install_state(home_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    sp = get_state_path(home_dir)
    if not sp.exists():
        return None
    return read_json_safe(sp)


def save_install_state(state: Dict[str, Any], home_dir: Optional[Path] = None) -> Path:
    sp = get_state_path(home_dir)
    write_json_clean(sp, state, create_backup=False)
    return sp


# ---------------------------------------------------------------------------
# Python / .venv Setup
# ---------------------------------------------------------------------------


def setup_python_env(repo_root: Path, use_venv: bool) -> str:
    if not use_venv:
        return str(Path(sys.executable).resolve())

    venv_dir = repo_root / ".venv"
    venv_python = (
        venv_dir / "Scripts" / "python.exe"
        if os.name == "nt"
        else venv_dir / "bin" / "python"
    )
    if not venv_python.exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
    req = repo_root / "requirements.txt"
    if req.exists():
        subprocess.run(
            [str(venv_python), "-m", "pip", "install", "--quiet", "-r", str(req)],
            check=False,
        )
    return str(venv_python.resolve())


# ---------------------------------------------------------------------------
# Core Install / Reconfigure Operation
# ---------------------------------------------------------------------------


def _remove_path_force(target: Path) -> None:
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.is_dir():
        shutil.rmtree(target)


def install_or_reconfigure(
    repo_root: Path,
    *,
    mode: str = "register",
    use_venv: bool = False,
    brain_db_path: Optional[Path | str] = None,
    antigravity_paths: Optional[Dict[str, str]] = None,
    home_dir: Optional[Path] = None,
    previous_state: Optional[Dict[str, Any]] = None,
    disabled_skills: Optional[List[str]] = None,
    profile: Optional[str] = None,
) -> Dict[str, Any]:
    if mode not in ("register", "copy", "symlink"):
        raise ValueError(f"Unsupported mode: {mode}")

    repo_root = repo_root.resolve()
    version = read_repo_version(repo_root)
    paths = dict(antigravity_paths or AntigravityAdapter.detect_paths(home_dir))
    brain_db = (
        Path(brain_db_path).expanduser().resolve()
        if brain_db_path
        else (get_brain_dir(home_dir) / "brain.db").resolve()
    )

    config_dir = Path(paths["config_dir"])
    skills_dir = Path(paths["skills_dir"])
    skills_json_path = Path(paths["skills_json"])
    workflows_dir = Path(paths["workflows_dir"])
    global_rules_path = Path(paths["global_rules"])
    mcp_config_path = Path(paths["mcp_config"])

    config_dir.mkdir(parents=True, exist_ok=True)
    skills_dir.mkdir(parents=True, exist_ok=True)
    workflows_dir.mkdir(parents=True, exist_ok=True)
    brain_db.parent.mkdir(parents=True, exist_ok=True)

    python_exe = setup_python_env(repo_root, use_venv)
    repo_skills = discover_repo_skills(repo_root)
    repo_workflows = discover_repo_workflows(repo_root)
    active_profile = profile or (previous_state.get("active_profile") if previous_state else None) or "all"
    if disabled_skills is not None:
        disabled_set = set(disabled_skills)
    elif profile is not None:
        disabled_set = set(resolve_profile_disabled_skills(repo_root, profile))
    elif previous_state is not None:
        disabled_set = set(previous_state.get("disabled_skills", []))
    else:
        disabled_set = set()
    active_skills = [s for s in repo_skills if s not in disabled_set]
    backups: List[str] = []

    # 1. Clean up ghost skills/workflows if reconfiguring or updating
    old_repo_root = previous_state.get("repo_root") if previous_state else None
    old_mode = previous_state.get("mode") if previous_state else None
    prev_skills = set(previous_state.get("installed_skills", [])) if previous_state else set()
    prev_workflows = set(previous_state.get("installed_workflows", [])) if previous_state else set()

    # Remove old skills.json path if repo relocated or mode switched away from register
    if skills_json_path.exists() and old_repo_root:
        old_skills_posix = normalize_posix_path(Path(old_repo_root) / "skills")
        cur_skills_posix = normalize_posix_path(repo_root / "skills")
        if old_skills_posix != cur_skills_posix or mode != "register":
            sj = read_json_safe(skills_json_path)
            entries = sj.get("entries")
            if isinstance(entries, list):
                new_entries = [
                    e for e in entries
                    if not (isinstance(e, dict) and e.get("path") == old_skills_posix)
                ]
                if len(new_entries) != len(entries):
                    sj["entries"] = new_entries
                    bak = write_json_clean(skills_json_path, sj, create_backup=True)
                    if bak:
                        backups.append(str(bak))

    # Remove ghost skills from skills_dir (or all old copied/symlinked skills if switching to register)
    skills_to_purge = prev_skills if mode == "register" else (prev_skills - set(repo_skills))
    if old_mode in ("copy", "symlink") or mode in ("copy", "symlink"):
        for sk_name in skills_to_purge:
            t = skills_dir / sk_name
            if t.exists() or t.is_symlink():
                _remove_path_force(t)

    # Remove ghost workflows
    for wf_name in prev_workflows - set(repo_workflows):
        t = workflows_dir / wf_name
        if t.exists() or t.is_symlink():
            _remove_path_force(t)

    # 2. Install Skills according to selected mode (respecting disabled_skills)
    skills_src = repo_root / "skills"
    if mode == "register":
        sj = read_json_safe(skills_json_path)
        entries = sj.setdefault("entries", [])
        if not isinstance(entries, list):
            entries = []
            sj["entries"] = entries
        target_posix = normalize_posix_path(skills_src)
        entry_obj: Dict[str, Any] = {"path": target_posix}
        if disabled_set:
            entry_obj["exclude"] = sorted(disabled_set)
        replaced = False
        for i, e in enumerate(entries):
            if isinstance(e, dict) and e.get("path") == target_posix:
                entries[i] = entry_obj
                replaced = True
                break
        if not replaced:
            entries.append(entry_obj)
        bak = write_json_clean(skills_json_path, sj, create_backup=True)
        if bak:
            backups.append(str(bak))
    else:
        for sk_name in disabled_set:
            t = skills_dir / sk_name
            if t.exists() or t.is_symlink():
                _remove_path_force(t)
        for sk_name in active_skills:
            src = skills_src / sk_name
            dst = skills_dir / sk_name
            if dst.exists() or dst.is_symlink():
                _remove_path_force(dst)
            if mode == "symlink":
                os.symlink(src, dst, target_is_directory=True)
            else:
                shutil.copytree(src, dst)

    # 3. Install Slash-Command Workflows (<workflows_dir>/<name>/SKILL.md)
    for wf_name in repo_workflows:
        wf_src = repo_root / "workflows" / f"{wf_name}.md"
        wf_dst_dir = workflows_dir / wf_name
        wf_dst_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(wf_src, wf_dst_dir / "SKILL.md")

    # 4. Inject Marked Global Rules Block into GEMINI.md (preserving user rules)
    global_rules_path.parent.mkdir(parents=True, exist_ok=True)
    existing_rules = ""
    if global_rules_path.exists():
        bak = backup_file(global_rules_path)
        if bak:
            backups.append(str(bak))
        existing_rules = global_rules_path.read_text(encoding="utf-8-sig")
    new_rules = inject_marked_block(existing_rules, build_global_rules_block(repo_root, version))
    global_rules_path.write_text(new_rules, encoding="utf-8")

    # 5. Merge `agent-brain` into mcp_config.json (preserving all other MCP servers)
    mcp_data = read_json_safe(mcp_config_path)
    servers = mcp_data.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        servers = {}
        mcp_data["mcpServers"] = servers

    servers["agent-brain"] = {
        "command": normalize_posix_path(python_exe),
        "args": [normalize_posix_path(repo_root / "memory" / "mcp_server.py")],
        "env": {
            "BRAIN_DB_PATH": normalize_posix_path(brain_db),
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
        },
    }
    bak = write_json_clean(mcp_config_path, mcp_data, create_backup=True)
    if bak:
        backups.append(str(bak))

    # 6. Ensure Brain DB schema is initialized safely (never wipes existing records)
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from memory.brain_store import BrainStore

    BrainStore(brain_db)

    # 7. Save persistent install_state.json
    now = utc_now_iso()
    state = {
        "schema_version": STATE_SCHEMA_VERSION,
        "installed_version": version,
        "installed_at": previous_state.get("installed_at", now) if previous_state else now,
        "updated_at": now,
        "target_ide": AntigravityAdapter.ide_name,
        "repo_root": str(repo_root),
        "mode": mode,
        "use_venv": bool(use_venv),
        "python_executable": python_exe,
        "brain_db_path": str(brain_db),
        "antigravity_paths": paths,
        "active_profile": active_profile,
        "installed_skills": repo_skills,
        "disabled_skills": sorted(disabled_set),
        "installed_workflows": repo_workflows,
    }
    state_path = save_install_state(state, home_dir=home_dir)

    return {
        "state": state,
        "state_path": str(state_path),
        "backups": backups,
        "removed_skills": sorted(skills_to_purge),
        "removed_workflows": sorted(prev_workflows - set(repo_workflows)),
    }


# ---------------------------------------------------------------------------
# Updater Engine (Zero-Prompt, Relocate-Aware, Ghost-Cleanup, DB-Safe)
# ---------------------------------------------------------------------------


def _try_git_pull(repo_root: Path) -> Tuple[bool, str]:
    if not (repo_root / ".git").exists():
        return False, "Not a git repository (skipping --git-pull)."
    status = subprocess.run(
        ["git", "-C", str(repo_root), "status", "--porcelain"],
        capture_output=True,
        text=True,
    )
    if status.returncode != 0:
        return False, f"git status failed: {status.stderr.strip()}"
    if status.stdout.strip():
        return False, "Working tree has uncommitted changes. Commit or stash before --git-pull."
    pull = subprocess.run(
        ["git", "-C", str(repo_root), "pull", "--ff-only"],
        capture_output=True,
        text=True,
    )
    if pull.returncode != 0:
        return False, f"git pull failed: {pull.stderr.strip()}"
    return True, pull.stdout.strip() or "Already up to date."


def update_installation(
    repo_root: Path,
    *,
    home_dir: Optional[Path] = None,
    dry_run: bool = False,
    check_only: bool = False,
    git_pull: bool = False,
    profile: Optional[str] = None,
) -> Dict[str, Any]:
    repo_root = repo_root.resolve()
    state = load_install_state(home_dir)
    if state is None:
        return {
            "ok": False,
            "error": "No existing installation found (~/.agent-brain/install_state.json). Run `python install.py` first.",
        }

    git_note = None
    if git_pull and not dry_run and not check_only:
        ok_git, msg_git = _try_git_pull(repo_root)
        git_note = msg_git
        if not ok_git:
            return {"ok": False, "error": msg_git}

    old_version = state.get("installed_version", "0.0.0")
    new_version = read_repo_version(repo_root)
    old_repo = Path(state["repo_root"]).resolve()
    relocated = old_repo != repo_root

    prev_skills = set(state.get("installed_skills", []))
    new_skills = set(discover_repo_skills(repo_root))
    prev_workflows = set(state.get("installed_workflows", []))
    new_workflows = set(discover_repo_workflows(repo_root))

    plan = {
        "ok": True,
        "dry_run": dry_run,
        "check_only": check_only,
        "old_version": old_version,
        "new_version": new_version,
        "relocated": relocated,
        "old_repo_root": str(old_repo),
        "new_repo_root": str(repo_root),
        "mode": state.get("mode", "register"),
        "skills_added": sorted(new_skills - prev_skills),
        "skills_removed": sorted(prev_skills - new_skills),
        "workflows_added": sorted(new_workflows - prev_workflows),
        "workflows_removed": sorted(prev_workflows - new_workflows),
        "brain_db_path": state.get("brain_db_path"),
        "git_pull_note": git_note,
    }

    if dry_run or check_only:
        return plan

    # Safe Brain DB online backup before update (WAL-safe sqlite3.Connection.backup, DATA-01)
    brain_db = Path(state["brain_db_path"]).expanduser().resolve()
    db_backup_path = None
    if brain_db.exists():
        backups_dir = get_brain_dir(home_dir) / "backups"
        backups_dir.mkdir(parents=True, exist_ok=True)
        db_backup_path = backups_dir / f"brain.{timestamp_slug()}.db"
        from memory.semantic_search import backup_sqlite_db, rotate_backups

        backup_sqlite_db(brain_db, db_backup_path)
        rotate_backups(backups_dir, keep=10)

    res = install_or_reconfigure(
        repo_root,
        mode=state.get("mode", "register"),
        use_venv=bool(state.get("use_venv", False)),
        brain_db_path=brain_db,
        antigravity_paths=state.get("antigravity_paths"),
        home_dir=home_dir,
        previous_state=state,
        profile=profile,
    )
    doctor = run_doctor(repo_root, home_dir=home_dir)

    plan["db_backup"] = str(db_backup_path) if db_backup_path else None
    plan["backups"] = res["backups"]
    plan["doctor"] = doctor
    return plan


# ---------------------------------------------------------------------------
# Health Check (Doctor)
# ---------------------------------------------------------------------------


def run_doctor(repo_root: Path, *, home_dir: Optional[Path] = None) -> Dict[str, Any]:
    repo_root = repo_root.resolve()
    checks: List[Dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    state = load_install_state(home_dir)
    if state is None:
        add("install_state", False, f"Missing {get_state_path(home_dir)}")
        return {"ok": False, "checks": checks}

    installed_ver = state.get("installed_version", "unknown")
    repo_ver = read_repo_version(repo_root)
    ver_match = installed_ver == repo_ver
    add(
        "version_sync",
        ver_match,
        f"installed={installed_ver}, repo={repo_ver}"
        + ("" if ver_match else " (run `python update.py`)"),
    )

    paths = state.get("antigravity_paths", {})
    mcp_path = Path(paths.get("mcp_config", ""))
    skills_json_path = Path(paths.get("skills_json", ""))
    rules_path = Path(paths.get("global_rules", ""))
    brain_db = Path(state.get("brain_db_path", ""))

    # JSON & BOM checks
    for label, p in (("mcp_config.json", mcp_path), ("skills.json", skills_json_path)):
        if label == "skills.json" and state.get("mode") != "register" and not p.exists():
            add(label, True, f"Not required in '{state.get('mode')}' mode")
            continue
        if not p.exists():
            add(label, False, f"File missing: {p}")
            continue
        bom = has_utf8_bom(p)
        try:
            data = read_json_safe(p)
            if label == "mcp_config.json":
                has_entry = "agent-brain" in (data.get("mcpServers") or {})
                add(
                    label,
                    (not bom) and has_entry,
                    f"valid JSON, BOM={'YES (bad)' if bom else 'no'}, agent-brain={'present' if has_entry else 'MISSING'}",
                )
            else:
                add(label, not bom, f"valid JSON, BOM={'YES (bad)' if bom else 'no'}")
        except Exception as exc:
            add(label, False, f"Invalid JSON: {exc}")

    # Global rules marker check
    if rules_path.exists():
        txt = rules_path.read_text(encoding="utf-8-sig")
        has_markers = MARKER_START in txt and MARKER_END in txt
        add("global_rules", has_markers, f"{rules_path} (markers={'present' if has_markers else 'MISSING'})")
    else:
        add("global_rules", False, f"Missing {rules_path}")

    # Brain DB check
    try:
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        from memory.brain_store import BrainStore

        stats = BrainStore(brain_db).stats()
        add(
            "brain_db",
            True,
            f"{brain_db} ({stats['total_memories']} memories, {stats['total_links']} links)",
        )
    except Exception as exc:
        add("brain_db", False, f"DB check failed: {exc}")

    # Live MCP subprocess initialize handshake test
    mcp_server_py = Path(state.get("repo_root", str(repo_root))) / "memory" / "mcp_server.py"
    py_exe = state.get("python_executable", sys.executable)
    if mcp_server_py.exists():
        env = os.environ.copy()
        env["BRAIN_DB_PATH"] = str(brain_db)
        init_req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "aiskillset-doctor", "version": repo_ver},
                },
            }
        ) + "\n"
        try:
            proc = subprocess.run(
                [py_exe, str(mcp_server_py)],
                input=init_req,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
            )
            lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
            if proc.returncode == 0 and len(lines) == 1:
                reply = json.loads(lines[0])
                srv = reply.get("result", {}).get("serverInfo", {}).get("name")
                add("mcp_handshake", srv == "agent-brain-mcp", f"initialize OK (server={srv}, stdout clean)")
            else:
                add("mcp_handshake", False, f"rc={proc.returncode}, stdout_lines={len(lines)}, stderr={proc.stderr.strip()[:120]}")
        except Exception as exc:
            add("mcp_handshake", False, f"Subprocess failed: {exc}")
    else:
        add("mcp_handshake", False, f"Missing {mcp_server_py}")

    all_ok = all(c["ok"] for c in checks)
    return {
        "ok": all_ok,
        "installed_version": installed_ver,
        "repo_version": repo_ver,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Safe Uninstall (Preserves brain.db, other MCP servers, and user rules)
# ---------------------------------------------------------------------------


def uninstall_aiskillset(repo_root: Path, *, home_dir: Optional[Path] = None) -> Dict[str, Any]:
    state = load_install_state(home_dir)
    if state is None:
        return {"ok": False, "error": "No AiSkillSet installation state found."}

    paths = state.get("antigravity_paths", {})
    skills_dir = Path(paths.get("skills_dir", ""))
    skills_json_path = Path(paths.get("skills_json", ""))
    workflows_dir = Path(paths.get("workflows_dir", ""))
    global_rules_path = Path(paths.get("global_rules", ""))
    mcp_config_path = Path(paths.get("mcp_config", ""))

    removed_items: List[str] = []

    # 1. Remove skills registration or copied/symlinked skill folders
    if state.get("mode") == "register" and skills_json_path.exists():
        sj = read_json_safe(skills_json_path)
        entries = sj.get("entries")
        target_posix = normalize_posix_path(Path(state["repo_root"]) / "skills")
        if isinstance(entries, list):
            new_entries = [
                e for e in entries if not (isinstance(e, dict) and e.get("path") == target_posix)
            ]
            if len(new_entries) != len(entries):
                sj["entries"] = new_entries
                write_json_clean(skills_json_path, sj, create_backup=True)
                removed_items.append(f"skills.json entry: {target_posix}")
    else:
        for sk_name in state.get("installed_skills", []):
            t = skills_dir / sk_name
            if t.exists() or t.is_symlink():
                _remove_path_force(t)
                removed_items.append(f"skill: {sk_name}")

    # 2. Remove installed workflow folders
    for wf_name in state.get("installed_workflows", []):
        t = workflows_dir / wf_name
        if t.exists() or t.is_symlink():
            _remove_path_force(t)
            removed_items.append(f"workflow: {wf_name}")

    # 3. Strip ONLY AISKILLSET marker block from global rules
    if global_rules_path.exists():
        raw = global_rules_path.read_text(encoding="utf-8-sig")
        cleaned, changed = remove_marked_block(raw)
        if changed:
            backup_file(global_rules_path)
            global_rules_path.write_text(cleaned, encoding="utf-8")
            removed_items.append(f"global_rules block in {global_rules_path}")

    # 4. Remove ONLY 'agent-brain' from mcp_config.json (preserve other MCP servers)
    if mcp_config_path.exists():
        mcp = read_json_safe(mcp_config_path)
        servers = mcp.get("mcpServers")
        if isinstance(servers, dict) and "agent-brain" in servers:
            del servers["agent-brain"]
            write_json_clean(mcp_config_path, mcp, create_backup=True)
            removed_items.append("mcp_config.json: agent-brain")

    # 5. Remove install_state.json (NEVER touch brain.db!)
    sp = get_state_path(home_dir)
    if sp.exists():
        sp.unlink()
        removed_items.append(str(sp))

    return {
        "ok": True,
        "removed": removed_items,
        "preserved_brain_db": state.get("brain_db_path"),
    }

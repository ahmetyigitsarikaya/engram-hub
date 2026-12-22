#!/usr/bin/env python3
"""
Universal Multi-IDE Global Sync Engine (`tools/ide_sync.py`).

Detects, syncs, and cleanly disconnects engram-hub rules, skills, and the
`agent-brain` MCP server across major AI coding apps:
  - Google Antigravity (`antigravity`)
  - Claude Code (`claude`)
  - Cursor (`cursor`)
  - OpenAI Codex CLI (`codex`)
  - OpenCode (`opencode`)
  - Windsurf (`windsurf`)

All operations are strictly non-destructive:
  - Global rules and TOML files use AISKILLSET marker blocks only.
  - JSON MCP configs merge/remove only the `agent-brain` key.
  - Synced skills are tracked via `.engram_synced_manifest.json` so user-created
    skills in any IDE are never deleted on sync or unsync.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from installer_adapters import (
    AntigravityAdapter,
    MARKER_END,
    MARKER_START,
    build_global_rules_block,
    discover_profiles,
    discover_repo_skills,
    get_home_dir,
    inject_marked_block,
    normalize_posix_path,
    remove_marked_block,
)
from installer_core import install_or_reconfigure, load_install_state

TOML_MARKER_START = "# AISKILLSET:START"
TOML_MARKER_END = "# AISKILLSET:END"
SYNC_MANIFEST_NAME = ".engram_synced_manifest.json"

SUPPORTED_GLOBAL_IDES = ("antigravity", "claude", "cursor", "codex", "opencode", "windsurf")

IDE_METADATA: Dict[str, Dict[str, str]] = {
    "antigravity": {
        "name": "Google Antigravity",
        "category": "ide",
        "mcp_format": "mcp_config.json",
    },
    "claude": {
        "name": "Claude Code",
        "category": "cli",
        "mcp_format": "~/.claude.json",
    },
    "cursor": {
        "name": "Cursor",
        "category": "ide",
        "mcp_format": "~/.cursor/mcp.json",
    },
    "codex": {
        "name": "OpenAI Codex CLI",
        "category": "cli",
        "mcp_format": "~/.codex/config.toml",
    },
    "opencode": {
        "name": "OpenCode",
        "category": "cli",
        "mcp_format": "~/.config/opencode/opencode.json",
    },
    "windsurf": {
        "name": "Windsurf",
        "category": "ide",
        "mcp_format": "mcp_config.json",
    },
}


def _read_version(repo_root: Path) -> str:
    vf = repo_root / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "2.3.0"


def _resolve_profile_skills(repo_root: Path, profile_name: str) -> List[str]:
    profiles = discover_profiles(repo_root)
    all_skills = discover_repo_skills(repo_root)
    if profile_name == "all" or profile_name not in profiles:
        return all_skills
    ps = profiles[profile_name].get("skills", ["*"])
    if "*" in ps:
        return all_skills
    allowed = set(ps)
    return [s for s in all_skills if s in allowed]


def _read_json_safe(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8-sig").strip()
    if not raw:
        return {}
    data = json.loads(raw)
    return data if isinstance(data, dict) else {}


def _write_json_safe(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _mcp_command_pair(repo_root: Path) -> Tuple[str, str]:
    py_exe = normalize_posix_path(Path(sys.executable))
    mcp_script = normalize_posix_path(repo_root / "memory" / "mcp_server.py")
    return py_exe, mcp_script


def _build_toml_mcp_block(py_exe: str, mcp_script: str) -> str:
    return (
        f"{TOML_MARKER_START}\n"
        f"[mcp_servers.agent-brain]\n"
        f'command = "{py_exe}"\n'
        f'args = ["{mcp_script}"]\n'
        f"{TOML_MARKER_END}"
    )


def _inject_toml_block(existing: str, block: str) -> str:
    pat = re.compile(re.escape(TOML_MARKER_START) + r".*?" + re.escape(TOML_MARKER_END), re.DOTALL)
    if pat.search(existing):
        return pat.sub(lambda _m: block, existing, count=1).rstrip() + "\n"
    if not existing.strip():
        return block + "\n"
    return existing.rstrip() + "\n\n" + block + "\n"


def _remove_toml_block(existing: str) -> Tuple[str, bool]:
    pat = re.compile(r"\n*" + re.escape(TOML_MARKER_START) + r".*?" + re.escape(TOML_MARKER_END) + r"\n*", re.DOTALL)
    if not pat.search(existing):
        return existing, False
    cleaned = pat.sub("\n\n", existing, count=1).strip()
    return (cleaned + "\n") if cleaned else "", True


def get_ide_paths(ide: str, home_dir: Optional[Path] = None) -> Dict[str, Any]:
    home = get_home_dir(home_dir)
    if ide == "antigravity":
        paths = AntigravityAdapter.detect_paths(home)
        return {
            "detect_dirs": [home / ".gemini"],
            "rules_file": Path(paths["global_rules"]),
            "skills_dir": Path(paths["skills_dir"]),
            "mcp_config": Path(paths["mcp_config"]),
            "mcp_kind": "json_mcpServers",
        }
    if ide == "claude":
        return {
            "detect_dirs": [home / ".claude", home / ".claude.json"],
            "rules_file": home / ".claude" / "CLAUDE.md",
            "skills_dir": home / ".claude" / "skills",
            "mcp_config": home / ".claude.json",
            "mcp_kind": "json_mcpServers_stdio",
        }
    if ide == "cursor":
        return {
            "detect_dirs": [home / ".cursor"],
            "rules_file": home / ".cursor" / "rules" / "engram-core.mdc",
            "skills_dir": home / ".cursor" / "skills",
            "rules_dir": home / ".cursor" / "rules",
            "mcp_config": home / ".cursor" / "mcp.json",
            "mcp_kind": "json_mcpServers",
        }
    if ide == "codex":
        return {
            "detect_dirs": [home / ".codex"],
            "rules_file": home / ".codex" / "AGENTS.md",
            "skills_dir": home / ".codex" / "skills",
            "mcp_config": home / ".codex" / "config.toml",
            "mcp_kind": "toml_codex",
        }
    if ide == "opencode":
        cfg_root = home / ".config" / "opencode"
        return {
            "detect_dirs": [cfg_root],
            "rules_file": cfg_root / "AGENTS.md",
            "skills_dir": cfg_root / "skills",
            "mcp_config": cfg_root / "opencode.json",
            "mcp_kind": "json_opencode",
        }
    if ide == "windsurf":
        ws_root = home / ".codeium" / "windsurf"
        return {
            "detect_dirs": [ws_root],
            "rules_file": ws_root / "memories" / "global_rules.md",
            "skills_dir": ws_root / "skills",
            "mcp_config": ws_root / "mcp_config.json",
            "mcp_kind": "json_mcpServers",
        }
    raise ValueError(f"Unsupported global IDE target: {ide}. Supported: {', '.join(SUPPORTED_GLOBAL_IDES)}")


def _check_mcp_configured(mcp_path: Path, mcp_kind: str) -> bool:
    if not mcp_path.exists():
        return False
    try:
        if mcp_kind == "toml_codex":
            txt = mcp_path.read_text(encoding="utf-8-sig")
            return "[mcp_servers.agent-brain]" in txt
        data = _read_json_safe(mcp_path)
        if mcp_kind == "json_opencode":
            return isinstance(data.get("mcp"), dict) and "agent-brain" in data["mcp"]
        return isinstance(data.get("mcpServers"), dict) and "agent-brain" in data["mcpServers"]
    except Exception:
        return False


def _check_rules_configured(rules_path: Path) -> bool:
    if not rules_path.exists():
        return False
    try:
        return MARKER_START in rules_path.read_text(encoding="utf-8-sig")
    except Exception:
        return False


def _read_synced_manifest(skills_dir: Path) -> List[str]:
    mf = skills_dir / SYNC_MANIFEST_NAME
    if not mf.exists():
        return []
    try:
        data = json.loads(mf.read_text(encoding="utf-8"))
        return list(data.get("skills", [])) if isinstance(data, dict) else []
    except Exception:
        return []


def detect_ide_targets(
    *,
    repo_root: Path = REPO_ROOT,
    home_dir: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Inspect all supported global IDEs and report installation + sync status."""
    antigravity_state = load_install_state(home_dir)
    results: List[Dict[str, Any]] = []
    for ide in SUPPORTED_GLOBAL_IDES:
        layout = get_ide_paths(ide, home_dir)
        detected = any(Path(p).exists() for p in layout["detect_dirs"])
        rules_ok = _check_rules_configured(layout["rules_file"])
        mcp_ok = _check_mcp_configured(layout["mcp_config"], layout["mcp_kind"])
        if ide == "antigravity":
            skills_count = len(discover_repo_skills(repo_root)) if antigravity_state else 0
            synced = bool(antigravity_state and rules_ok and mcp_ok)
        else:
            synced_list = _read_synced_manifest(layout["skills_dir"])
            skills_count = len(synced_list)
            synced = bool(rules_ok and mcp_ok and skills_count > 0)
        results.append(
            {
                "id": ide,
                "name": IDE_METADATA[ide]["name"],
                "category": IDE_METADATA[ide]["category"],
                "mcp_format": IDE_METADATA[ide]["mcp_format"],
                "detected": detected,
                "synced": synced,
                "rules_configured": rules_ok,
                "mcp_configured": mcp_ok,
                "skills_synced": skills_count,
                "paths": {
                    "rules_file": str(layout["rules_file"]),
                    "skills_dir": str(layout["skills_dir"]),
                    "mcp_config": str(layout["mcp_config"]),
                },
            }
        )
    return results


def _sync_skills_dir(repo_root: Path, skills_dir: Path, skills: List[str]) -> int:
    skills_dir.mkdir(parents=True, exist_ok=True)
    prev = set(_read_synced_manifest(skills_dir))
    desired = set(skills)
    for stale in prev - desired:
        stale_dir = skills_dir / stale
        if stale_dir.is_dir():
            shutil.rmtree(stale_dir, ignore_errors=True)

    copied = 0
    for sk in skills:
        src = repo_root / "skills" / sk
        if not src.is_dir():
            continue
        dst = skills_dir / sk
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        copied += 1

    _write_json_safe(skills_dir / SYNC_MANIFEST_NAME, {"managed_by": "engram-hub", "skills": sorted(skills)})
    return copied


def _upsert_ide_mcp(mcp_path: Path, mcp_kind: str, repo_root: Path) -> None:
    py_exe, mcp_script = _mcp_command_pair(repo_root)
    if mcp_kind == "toml_codex":
        mcp_path.parent.mkdir(parents=True, exist_ok=True)
        existing = mcp_path.read_text(encoding="utf-8-sig") if mcp_path.exists() else ""
        updated = _inject_toml_block(existing, _build_toml_mcp_block(py_exe, mcp_script))
        mcp_path.write_text(updated, encoding="utf-8")
        return

    data = _read_json_safe(mcp_path)
    if mcp_kind == "json_opencode":
        mcp_map = data.setdefault("mcp", {})
        if not isinstance(mcp_map, dict):
            mcp_map = {}
            data["mcp"] = mcp_map
        mcp_map["agent-brain"] = {
            "type": "local",
            "command": [py_exe, mcp_script],
            "enabled": True,
        }
    else:
        servers = data.setdefault("mcpServers", {})
        if not isinstance(servers, dict):
            servers = {}
            data["mcpServers"] = servers
        entry: Dict[str, Any] = {"command": py_exe, "args": [mcp_script]}
        if mcp_kind == "json_mcpServers_stdio":
            entry["type"] = "stdio"
        servers["agent-brain"] = entry
    _write_json_safe(mcp_path, data)


def sync_ide(
    ide: str,
    *,
    repo_root: Path = REPO_ROOT,
    home_dir: Optional[Path] = None,
    profile: str = "all",
) -> Dict[str, Any]:
    """Sync rules, profile skills, and `agent-brain` MCP server to a target IDE."""
    if ide == "antigravity":
        res = install_or_reconfigure(repo_root, home_dir=home_dir, profile=profile)
        return {
            "ok": True,
            "ide": "antigravity",
            "profile": profile,
            "skills_synced": len(discover_repo_skills(repo_root)),
            "mcp_configured": True,
            "rules_configured": True,
            "state": res.get("state", {}),
        }

    layout = get_ide_paths(ide, home_dir)
    version = _read_version(repo_root)
    skills = _resolve_profile_skills(repo_root, profile)

    # 1. Rules (marked block)
    rules_file: Path = layout["rules_file"]
    rules_file.parent.mkdir(parents=True, exist_ok=True)
    block = build_global_rules_block(repo_root, version)
    if ide == "cursor":
        rules_file.write_text(
            f"---\ndescription: engram-hub core operating rules ({profile})\nalwaysApply: true\n---\n\n{block}\n",
            encoding="utf-8",
        )
    else:
        existing_rules = rules_file.read_text(encoding="utf-8-sig") if rules_file.exists() else ""
        rules_file.write_text(inject_marked_block(existing_rules, block), encoding="utf-8")

    # 2. Skills directory (manifest-tracked)
    copied = _sync_skills_dir(repo_root, layout["skills_dir"], skills)

    # 3. MCP server registration (`agent-brain`)
    _upsert_ide_mcp(layout["mcp_config"], layout["mcp_kind"], repo_root)

    return {
        "ok": True,
        "ide": ide,
        "name": IDE_METADATA[ide]["name"],
        "profile": profile,
        "skills_synced": copied,
        "mcp_configured": True,
        "rules_configured": True,
        "paths": {
            "rules_file": str(rules_file),
            "skills_dir": str(layout["skills_dir"]),
            "mcp_config": str(layout["mcp_config"]),
        },
    }


def unsync_ide(
    ide: str,
    *,
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Cleanly remove engram-hub managed rules, skills, and MCP entry from a target IDE."""
    if ide == "antigravity":
        raise ValueError("Use `engram_cli.py install --uninstall` to remove the primary Antigravity installation.")

    layout = get_ide_paths(ide, home_dir)
    removed_skills = 0

    # 1. Remove only engram-hub managed skills
    skills_dir: Path = layout["skills_dir"]
    for sk in _read_synced_manifest(skills_dir):
        d = skills_dir / sk
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
            removed_skills += 1
    mf = skills_dir / SYNC_MANIFEST_NAME
    if mf.exists():
        mf.unlink()

    # 2. Remove managed rules block (or engram-core.mdc for Cursor)
    rules_file: Path = layout["rules_file"]
    rules_removed = False
    if rules_file.exists():
        if ide == "cursor" and rules_file.name == "engram-core.mdc":
            rules_file.unlink()
            rules_removed = True
        else:
            cleaned, changed = remove_marked_block(rules_file.read_text(encoding="utf-8-sig"))
            if changed:
                rules_file.write_text(cleaned, encoding="utf-8")
                rules_removed = True

    # 3. Remove `agent-brain` from MCP config
    mcp_path: Path = layout["mcp_config"]
    mcp_removed = False
    if mcp_path.exists():
        if layout["mcp_kind"] == "toml_codex":
            cleaned, changed = _remove_toml_block(mcp_path.read_text(encoding="utf-8-sig"))
            if changed:
                mcp_path.write_text(cleaned, encoding="utf-8")
                mcp_removed = True
        else:
            data = _read_json_safe(mcp_path)
            root_key = "mcp" if layout["mcp_kind"] == "json_opencode" else "mcpServers"
            bucket = data.get(root_key)
            if isinstance(bucket, dict) and "agent-brain" in bucket:
                del bucket["agent-brain"]
                _write_json_safe(mcp_path, data)
                mcp_removed = True

    return {
        "ok": True,
        "ide": ide,
        "removed_skills": removed_skills,
        "rules_removed": rules_removed,
        "mcp_removed": mcp_removed,
    }


def sync_multiple_ides(
    targets: List[str],
    *,
    repo_root: Path = REPO_ROOT,
    home_dir: Optional[Path] = None,
    profile: str = "all",
) -> Dict[str, Any]:
    """Sync one, several, or all detected IDEs in one call."""
    if not targets or "all" in targets:
        detected = [t["id"] for t in detect_ide_targets(repo_root=repo_root, home_dir=home_dir) if t["detected"]]
        resolved = detected or ["antigravity"]
    else:
        resolved = list(dict.fromkeys(targets))

    results: List[Dict[str, Any]] = []
    for ide in resolved:
        results.append(sync_ide(ide, repo_root=repo_root, home_dir=home_dir, profile=profile))
    return {"ok": True, "synced": results, "count": len(results)}


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="engram_cli.py ide",
        description="Detect, sync, and disconnect engram-hub across Antigravity, Claude Code, Cursor, Codex, OpenCode, and Windsurf.",
    )
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("list", help="List supported IDEs with local detection and sync status.")

    p_sync = sub.add_parser("sync", help="Sync rules, skills, and agent-brain MCP to one or more IDEs.")
    p_sync.add_argument(
        "--target",
        required=True,
        help="Target IDE(s) comma-separated: antigravity,claude,cursor,codex,opencode,windsurf or 'all' (detected).",
    )
    p_sync.add_argument("--profile", default="all", help="Skill profile to sync (default: all).")

    p_unsync = sub.add_parser("unsync", help="Disconnect engram-hub from a target IDE without touching user data.")
    p_unsync.add_argument(
        "--target",
        required=True,
        choices=("claude", "cursor", "codex", "opencode", "windsurf"),
    )

    args = p.parse_args(argv)
    if args.action == "list":
        print(json.dumps({"targets": detect_ide_targets(repo_root=REPO_ROOT)}, indent=2, ensure_ascii=False))
        return 0
    if args.action == "sync":
        targets = [t.strip().lower() for t in args.target.split(",") if t.strip()]
        res = sync_multiple_ides(targets, repo_root=REPO_ROOT, profile=args.profile)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.action == "unsync":
        res = unsync_ide(args.target)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())

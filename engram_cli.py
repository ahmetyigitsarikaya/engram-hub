#!/usr/bin/env python3
"""
Unified engram-hub v2.1.0 CLI (`engram_cli.py`).

Single entrypoint for all platform workflows:
  python engram_cli.py scan [path]
  python engram_cli.py audit [path] [--quick|--full|--only ...|--changed-only|--diff REF] [--format json|markdown|sarif]
  python engram_cli.py recommend [path]
  python engram_cli.py profile [list|set <name>]
  python engram_cli.py blueprint [list|export|apply]
  python engram_cli.py brain [save|search|list|recall-project|stats|...]
  python engram_cli.py cloud [login|status|sync|restore|logout]
  python engram_cli.py hub [--port N --no-browser]
  python engram_cli.py hook [install|uninstall] [path]
  python engram_cli.py ide [list|sync --target claude,cursor,codex,opencode,windsurf,antigravity,all|unsync --target IDE]
  python engram_cli.py export-ide --ide cursor|claude|codex|opencode|windsurf|vscode|agents [--profile P] [--target DIR]
  python engram_cli.py install [--yes|--doctor|--uninstall|--profile P]
  python engram_cli.py doctor
  python engram_cli.py update [--github|--dry-run|--check|--profile P]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _read_version() -> str:
    ver_file = REPO_ROOT / "VERSION"
    return ver_file.read_text(encoding="utf-8").strip() if ver_file.exists() else "2.2.2"


def _run_hub(rest: list[str]) -> int:
    import importlib.util

    spec = importlib.util.spec_from_file_location("_engram_hub_launcher", REPO_ROOT / "hub.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load hub.py")
    hub_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hub_mod)
    return int(hub_mod.main(rest))


def _run_profile(rest: list[str]) -> int:
    from installer_core import discover_profiles, load_install_state, update_installation

    p = argparse.ArgumentParser(prog="engram_cli.py profile")
    sub = p.add_subparsers(dest="subcmd", required=True)
    sub.add_parser("list")
    p_set = sub.add_parser("set")
    p_set.add_argument("name")
    parsed = p.parse_args(rest)
    if parsed.subcmd == "list":
        profs = discover_profiles(REPO_ROOT)
        st = load_install_state()
        active = st.get("active_profile", "all") if st else None
        print(json.dumps({"active_profile": active, "profiles": profs}, indent=2, ensure_ascii=False))
        return 0
    res = update_installation(REPO_ROOT, profile=parsed.name)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


def _dispatch_module(module_path: str, rest: list[str]) -> int:
    import importlib

    mod = importlib.import_module(module_path)
    return int(mod.main(rest))


_SIMPLE_COMMANDS = {
    "scan": "tools.project_scanner",
    "audit": "tools.audit_runner",
    "recommend": "tools.stack_recommender",
    "blueprint": "tools.blueprint_manager",
    "brain": "memory.memory_cli",
    "cloud": "memory.cloud_sync",
    "hook": "tools.git_hooks",
    "ide": "tools.ide_sync",
    "export-ide": "tools.ide_exporter",
    "install": "install",
    "update": "update",
}


def main(argv: list[str] | None = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    ver = _read_version()
    if not args_list or args_list[0] in ("-h", "--help"):
        print(__doc__.strip().replace("v2.1.0", f"v{ver}"))
        return 0
    if args_list[0] in ("-v", "--version"):
        print(f"engram-hub v{ver}")
        return 0

    cmd, rest = args_list[0], args_list[1:]
    if cmd in _SIMPLE_COMMANDS:
        return _dispatch_module(_SIMPLE_COMMANDS[cmd], rest)
    if cmd == "doctor":
        return _dispatch_module("install", ["--doctor", *rest])
    if cmd == "hub":
        return _run_hub(rest)
    if cmd == "profile":
        return _run_profile(rest)

    print(f"Unknown command '{cmd}'. Run `python engram_cli.py --help`.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())

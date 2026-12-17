#!/usr/bin/env python3
"""
Project Blueprint Manager (`tools/blueprint_manager.py`).

Packages reusable project files (design tokens, security/auth helpers, error
envelopes, Dockerfiles, etc.) into secret-redacted Blueprint entries in
`brain.db`, and applies saved Blueprints cleanly into new projects.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory.brain_store import BrainStore
from tools.audit_schema import DEFAULT_IGNORE_DIRS
from tools.pattern_extractor import SECRET_PATTERNS

DEFAULT_BLUEPRINT_FILENAMES = {
    "tokens.css",
    "theme.css",
    "security_utils.py",
    "errors.py",
    "logging_config.py",
    "dockerfile",
    "docker-compose.yml",
    "nginx.conf",
    ".engram.json",
}
MAX_BLUEPRINT_FILES = 12
MAX_FILE_BYTES = 48 * 1024


def _auto_discover_blueprint_files(root: Path) -> List[Path]:
    found: List[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in DEFAULT_IGNORE_DIRS for part in path.relative_to(root).parts):
            continue
        if path.name.lower() in DEFAULT_BLUEPRINT_FILENAMES:
            try:
                if path.stat().st_size <= MAX_FILE_BYTES:
                    found.append(path)
            except OSError:
                continue
        if len(found) >= MAX_BLUEPRINT_FILES:
            break
    return found


def export_blueprint(
    project_name: str,
    target_dir: str | Path,
    *,
    files: Optional[Sequence[str]] = None,
    title: Optional[str] = None,
    summary: Optional[str] = None,
    db_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    root = Path(target_dir).expanduser().resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Project directory not found: {root}")

    selected: List[Path] = []
    if files:
        for rel in files:
            candidate = (root / rel).resolve()
            if not str(candidate).startswith(str(root)):
                raise ValueError(f"Path outside project root blocked: {rel}")
            if candidate.is_file() and candidate.stat().st_size <= MAX_FILE_BYTES:
                selected.append(candidate)
    else:
        selected = _auto_discover_blueprint_files(root)

    if not selected:
        raise ValueError("No reusable blueprint files found. Pass --files explicitly.")

    bundle: Dict[str, str] = {}
    rel_list: List[str] = []
    for fp in selected[:MAX_BLUEPRINT_FILES]:
        rel = str(fp.relative_to(root)).replace("\\", "/")
        raw = fp.read_text(encoding="utf-8", errors="ignore")
        redacted = raw
        for pat, repl in SECRET_PATTERNS:
            redacted = pat.sub(repl, redacted)
        bundle[rel] = redacted
        rel_list.append(rel)

    bp_title = title or f"{project_name} Reusable Blueprint"
    bp_summary = summary or f"Reusable starter blueprint ({len(rel_list)} files): {', '.join(rel_list[:5])}"
    store = BrainStore(db_path)
    saved = store.save_memory(
        project_name=project_name,
        title=bp_title,
        category="design_system" if any(r.endswith(".css") for r in rel_list) else "architecture",
        tags=["blueprint", project_name.lower()],
        summary=bp_summary,
        content=f"Blueprint exported from {project_name} containing {len(rel_list)} secret-redacted files:\n- " + "\n- ".join(rel_list),
        code_snippet=json.dumps({"schema": "engram-blueprint-v1", "files": bundle}, indent=2, ensure_ascii=False),
        source_files=rel_list,
    )
    mem = saved["memory"]
    return {
        "ok": True,
        "action": saved["action"],
        "memory_id": mem["id"],
        "project_name": mem["project_name"],
        "title": mem["title"],
        "files_included": rel_list,
    }


def list_blueprints(db_path: Optional[str | Path] = None) -> List[Dict[str, Any]]:
    store = BrainStore(db_path)
    return store.list_memories(tag="blueprint", limit=50)


def apply_blueprint(
    memory_id: int,
    dest_dir: str | Path,
    *,
    db_path: Optional[str | Path] = None,
    dry_run: bool = False,
    overwrite: bool = False,
) -> Dict[str, Any]:
    store = BrainStore(db_path)
    mem = store.get_memory(int(memory_id))
    if not mem:
        raise ValueError(f"Blueprint memory #{memory_id} not found.")
    try:
        payload = json.loads(mem.get("code_snippet") or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError(f"Memory #{memory_id} does not contain a valid blueprint JSON payload.") from exc

    files_map = payload.get("files")
    if payload.get("schema") != "engram-blueprint-v1" or not isinstance(files_map, dict):
        raise ValueError(f"Memory #{memory_id} is not an engram-blueprint-v1 entry.")

    dest = Path(dest_dir).expanduser().resolve()
    if not dry_run:
        dest.mkdir(parents=True, exist_ok=True)

    applied: List[str] = []
    skipped: List[str] = []
    for rel, content in files_map.items():
        rel_clean = str(rel).replace("\\", "/").lstrip("/")
        if ".." in Path(rel_clean).parts:
            raise ValueError(f"Unsafe path traversal blocked in blueprint: {rel}")
        out_path = (dest / rel_clean).resolve()
        if not str(out_path).startswith(str(dest)):
            raise ValueError(f"Target path escapes destination directory: {rel}")
        if out_path.exists() and not overwrite:
            skipped.append(rel_clean)
            continue
        if not dry_run:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(str(content), encoding="utf-8")
        applied.append(rel_clean)

    return {
        "ok": True,
        "memory_id": int(memory_id),
        "title": mem["title"],
        "target_dir": str(dest),
        "dry_run": dry_run,
        "applied": applied,
        "skipped": skipped,
    }


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Export, list, and apply reusable project Blueprints via brain.db")
    p.add_argument("--db", default=None, help="Override brain.db path")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List saved Blueprints in brain.db")

    p_exp = sub.add_parser("export", help="Export reusable project files into a Blueprint in brain.db")
    p_exp.add_argument("target", nargs="?", default=".", help="Source project directory")
    p_exp.add_argument("--project", required=True, help="Project name")
    p_exp.add_argument("--title", default=None, help="Blueprint title")
    p_exp.add_argument("--files", default="", help="Comma-separated relative file paths (optional auto-detect)")

    p_app = sub.add_parser("apply", help="Apply a saved Blueprint into a target directory")
    p_app.add_argument("memory_id", type=int, help="Blueprint memory ID")
    p_app.add_argument("dest", nargs="?", default=".", help="Destination project directory")
    p_app.add_argument("--dry-run", action="store_true")
    p_app.add_argument("--overwrite", action="store_true")

    args = p.parse_args(argv)
    if args.cmd == "list":
        print(json.dumps({"blueprints": list_blueprints(args.db)}, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "export":
        file_list = [f.strip() for f in args.files.split(",") if f.strip()] or None
        res = export_blueprint(args.project, args.target, files=file_list, title=args.title, db_path=args.db)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "apply":
        res = apply_blueprint(args.memory_id, args.dest, db_path=args.db, dry_run=args.dry_run, overwrite=args.overwrite)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())

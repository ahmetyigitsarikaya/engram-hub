#!/usr/bin/env python3
"""
CLI interface for AiSkillSet Persistent Memory Engine (agent-brain).

Supports both human-readable and --json output for single-line agent invocation.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Ensure package import works whether run as script or module
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory.brain_store import VALID_CATEGORIES, VALID_RELATIONS, BrainStore


def _emit(data: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    if isinstance(data, list):
        if not data:
            print("(no memories found)")
            return
        for it in data:
            tags = ", ".join(it.get("tags", []))
            score = f" [score={it['relevance_score']}]" if "relevance_score" in it else ""
            print(
                f"#{it['id']} [{it['category']}] {it['project_name']} :: {it['title']}{score}"
            )
            if it.get("summary"):
                print(f"    {it['summary']}")
            if tags:
                print(f"    tags: {tags}")
        return

    if isinstance(data, dict):
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    print(data)


def _read_optional_file(text: str | None, file_path: str | None) -> str:
    if file_path:
        return Path(file_path).read_text(encoding="utf-8")
    return text or ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="memory_cli",
        description="AiSkillSet Persistent Cross-Project Memory CLI (SQLite + FTS5)",
    )
    parser.add_argument("--db", default=None, help="Override database path (or use BRAIN_DB_PATH)")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output pure JSON")

    sub = parser.add_subparsers(dest="command", required=True)

    # save
    p_save = sub.add_parser("save", help="Save or smart-upsert a memory entry")
    p_save.add_argument("--project", required=True)
    p_save.add_argument("--title", required=True)
    p_save.add_argument("--category", required=True, choices=VALID_CATEGORIES)
    p_save.add_argument("--summary", default="")
    p_save.add_argument("--content", default="")
    p_save.add_argument("--content-file", default=None)
    p_save.add_argument("--code", default="")
    p_save.add_argument("--code-file", default=None)
    p_save.add_argument("--tags", default="", help="Comma-separated tags or JSON array")
    p_save.add_argument("--files", default="", help="Comma-separated source file paths")
    p_save.add_argument("--no-dedupe", action="store_true", help="Force insert without deduplication")

    # search
    p_search = sub.add_parser("search", help="BM25 FTS5 search with TR/EN normalization")
    p_search.add_argument("query", nargs="?", default="")
    p_search.add_argument("--project", default=None)
    p_search.add_argument("--category", default=None, choices=VALID_CATEGORIES)
    p_search.add_argument("--tags", default=None)
    p_search.add_argument("--limit", type=int, default=10)
    p_search.add_argument("--full", action="store_true", help="Include full content and code")

    # get
    p_get = sub.add_parser("get", help="Get full details + links for a memory by ID")
    p_get.add_argument("id", type=int)

    # list
    p_list = sub.add_parser("list", help="List memories with optional filters")
    p_list.add_argument("--project", default=None)
    p_list.add_argument("--category", default=None, choices=VALID_CATEGORIES)
    p_list.add_argument("--tag", default=None)
    p_list.add_argument("--limit", type=int, default=50)
    p_list.add_argument("--offset", type=int, default=0)

    # recall-project
    p_rec = sub.add_parser("recall-project", help="Recall patterns/modules from another project")
    p_rec.add_argument("project")
    p_rec.add_argument("--query", default=None)
    p_rec.add_argument("--category", default=None, choices=VALID_CATEGORIES)
    p_rec.add_argument("--limit", type=int, default=20)

    # link
    p_link = sub.add_parser("link", help="Create a knowledge-graph link between two memories")
    p_link.add_argument("source_id", type=int)
    p_link.add_argument("target_id", type=int)
    p_link.add_argument("--relation", default="related_to", choices=VALID_RELATIONS)
    p_link.add_argument("--note", default="")

    # update
    p_upd = sub.add_parser("update", help="Update an existing memory entry")
    p_upd.add_argument("id", type=int)
    p_upd.add_argument("--project", default=None)
    p_upd.add_argument("--title", default=None)
    p_upd.add_argument("--category", default=None, choices=VALID_CATEGORIES)
    p_upd.add_argument("--summary", default=None)
    p_upd.add_argument("--content", default=None)
    p_upd.add_argument("--code", default=None)
    p_upd.add_argument("--tags", default=None)
    p_upd.add_argument("--files", default=None)

    # delete
    p_del = sub.add_parser("delete", help="Delete a memory entry by ID")
    p_del.add_argument("id", type=int)

    # export
    p_exp = sub.add_parser("export", help="Export entire brain to JSON")
    p_exp.add_argument("--output", default=None, help="File path to write JSON backup")

    # import
    p_imp = sub.add_parser("import", help="Import memories and links from a JSON backup")
    p_imp.add_argument("input_file", help="Path to JSON export file")

    # stats
    sub.add_parser("stats", help="Show database summary statistics")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = BrainStore(args.db)

    try:
        if args.command == "save":
            res = store.save_memory(
                project_name=args.project,
                title=args.title,
                category=args.category,
                summary=args.summary,
                content=_read_optional_file(args.content, args.content_file),
                code_snippet=_read_optional_file(args.code, args.code_file),
                tags=args.tags,
                source_files=args.files,
                deduplicate=not args.no_dedupe,
            )
            _emit(res, args.as_json)
        elif args.command == "search":
            res = store.search_memory(
                args.query,
                project_name=args.project,
                category=args.category,
                tags=args.tags,
                limit=args.limit,
                include_content=args.full,
            )
            _emit(res, args.as_json)
        elif args.command == "get":
            res = store.get_memory(args.id)
            if res is None:
                print(f"Memory #{args.id} not found.", file=sys.stderr)
                return 1
            _emit(res, args.as_json)
        elif args.command == "list":
            res = store.list_memories(
                project_name=args.project,
                category=args.category,
                tag=args.tag,
                limit=args.limit,
                offset=args.offset,
            )
            _emit(res, args.as_json)
        elif args.command == "recall-project":
            res = store.recall_project(
                args.project,
                query=args.query,
                category=args.category,
                limit=args.limit,
            )
            _emit(res, args.as_json)
        elif args.command == "link":
            res = store.link_memories(
                args.source_id, args.target_id, relation=args.relation, note=args.note
            )
            _emit(res, args.as_json)
        elif args.command == "update":
            res = store.update_memory(
                args.id,
                project_name=args.project,
                title=args.title,
                category=args.category,
                summary=args.summary,
                content=args.content,
                code_snippet=args.code,
                tags=args.tags,
                source_files=args.files,
            )
            if res is None:
                print(f"Memory #{args.id} not found.", file=sys.stderr)
                return 1
            _emit(res, args.as_json)
        elif args.command == "delete":
            ok = store.delete_memory(args.id)
            _emit({"deleted": ok, "id": args.id}, args.as_json)
            return 0 if ok else 1
        elif args.command == "export":
            res = store.export_json(args.output)
            if args.output:
                _emit({"exported_to": str(Path(args.output).resolve()), "count": len(res["memories"])}, args.as_json)
            else:
                _emit(res, True)
        elif args.command == "import":
            res = store.import_json(args.input_file)
            _emit(res, args.as_json)
        elif args.command == "stats":
            _emit(store.stats(), args.as_json)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

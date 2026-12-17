#!/usr/bin/env python3
"""
Pattern Extractor — Sanitize & Distill Code Files for agent-brain Storage.

Reads one or more source files, redacts potential secrets, extracts structural
symbols (classes, functions, CSS custom properties, exports), infers category
and tags, and outputs a clean JSON payload ready for BrainStore.save_memory().
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory.brain_store import VALID_CATEGORIES, BrainStore

SECRET_PATTERNS = [
    (re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|auth)\s*[:=]\s*['\"][^'\"]{8,}['\"]"), r"\1 = '<REDACTED>'"),
    (re.compile(r"\b(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"), "<REDACTED_SECRET>"),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{16,}"), "Bearer <REDACTED_TOKEN>"),
]


def sanitize_code(code: str, max_lines: int = 120) -> str:
    cleaned = code
    for pat, repl in SECRET_PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    lines = [ln.rstrip() for ln in cleaned.splitlines()]
    # Collapse 3+ consecutive blank lines
    out: List[str] = []
    blank_run = 0
    for ln in lines:
        if not ln:
            blank_run += 1
            if blank_run <= 1:
                out.append(ln)
        else:
            blank_run = 0
            out.append(ln)
    if len(out) > max_lines:
        out = out[:max_lines] + [f"... (truncated to {max_lines} lines)"]
    return "\n".join(out).strip()


def extract_symbols(code: str, ext: str) -> List[str]:
    symbols: List[str] = []
    if ext == ".py":
        symbols.extend(re.findall(r"^(?:async\s+)?def\s+([a-zA-Z_][a-zA-Z0-9_]*)", code, re.MULTILINE))
        symbols.extend(re.findall(r"^class\s+([A-Za-z_][A-Za-z0-9_]*)", code, re.MULTILINE))
    elif ext in {".ts", ".tsx", ".js", ".jsx", ".vue", ".svelte"}:
        symbols.extend(
            re.findall(r"export\s+(?:default\s+)?(?:async\s+)?(?:function|const|class|interface|type)\s+([A-Za-z0-9_]+)", code)
        )
    elif ext in {".css", ".scss"}:
        symbols.extend(re.findall(r"(--[a-zA-Z0-9_-]+)\s*:", code))
    return list(dict.fromkeys(symbols))[:20]


def infer_category(path: Path, code: str) -> str:
    ext = path.suffix.lower()
    lower = str(path).lower()
    if ext in {".css", ".scss"} or "token" in lower or "theme" in lower:
        return "design_system"
    if ext in {".tsx", ".jsx", ".vue", ".svelte", ".html"}:
        return "frontend_pattern"
    if "docker" in lower or ".github" in lower or ext in {".yml", ".yaml"}:
        return "workflow"
    if ext in {".py", ".ts", ".js", ".go", ".rs"} and any(
        k in lower for k in ("api", "route", "service", "auth", "repo", "model", "middleware")
    ):
        return "backend_module"
    return "snippet"


def extract_pattern(
    file_path: str | Path,
    *,
    project_name: Optional[str] = None,
    title: Optional[str] = None,
    category: Optional[str] = None,
    summary: Optional[str] = None,
    max_lines: int = 120,
) -> Dict[str, Any]:
    p = Path(file_path).expanduser().resolve()
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")

    raw = p.read_text(encoding="utf-8", errors="replace")
    sanitized = sanitize_code(raw, max_lines=max_lines)
    ext = p.suffix.lower()
    symbols = extract_symbols(sanitized, ext)
    inferred_cat = category or infer_category(p, sanitized)
    proj = project_name or p.parent.name
    entry_title = title or f"{p.stem} ({inferred_cat.replace('_', ' ')})"

    tags = [ext.lstrip(".") or "code", inferred_cat]
    if "tailwind" in sanitized.lower():
        tags.append("tailwind")
    if "fastapi" in sanitized.lower():
        tags.append("fastapi")
    if "react" in sanitized.lower() or ext in {".tsx", ".jsx"}:
        tags.append("react")
    if "--bg-" in sanitized or "--text-" in sanitized:
        tags.append("design-tokens")

    auto_summary = summary or (
        f"Extracted reusable {inferred_cat.replace('_', ' ')} from {p.name}"
        + (f" defining {', '.join(symbols[:6])}." if symbols else ".")
    )
    content = (
        f"Source file: {p.name}\n"
        f"Symbols: {', '.join(symbols) if symbols else 'None detected'}\n"
        f"Sanitized for cross-project reuse (potential secrets redacted)."
    )

    return {
        "project_name": proj,
        "title": entry_title,
        "category": inferred_cat,
        "tags": list(dict.fromkeys(tags)),
        "summary": auto_summary,
        "content": content,
        "code_snippet": sanitized,
        "source_files": [str(p.name)],
        "symbols": symbols,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract and sanitize a code pattern for agent-brain")
    parser.add_argument("file", help="Path to source file to extract")
    parser.add_argument("--project", default=None)
    parser.add_argument("--title", default=None)
    parser.add_argument("--category", default=None, choices=VALID_CATEGORIES)
    parser.add_argument("--summary", default=None)
    parser.add_argument("--max-lines", type=int, default=120)
    parser.add_argument("--save", action="store_true", help="Directly save extracted pattern to agent-brain")
    parser.add_argument("--db", default=None, help="Optional DB path when using --save")
    args = parser.parse_args(argv)

    payload = extract_pattern(
        args.file,
        project_name=args.project,
        title=args.title,
        category=args.category,
        summary=args.summary,
        max_lines=args.max_lines,
    )
    if args.save:
        store = BrainStore(args.db)
        saved = store.save_memory(
            project_name=payload["project_name"],
            title=payload["title"],
            category=payload["category"],
            summary=payload["summary"],
            content=payload["content"],
            code_snippet=payload["code_snippet"],
            tags=payload["tags"],
            source_files=payload["source_files"],
        )
        print(json.dumps({"extracted": payload, "saved": saved}, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

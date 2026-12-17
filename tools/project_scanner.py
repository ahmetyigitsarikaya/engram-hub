#!/usr/bin/env python3
"""
Token-frugal Project Scanner for AI Agents.

Summarizes a project's directory tree, tech stack, key dependencies,
and entrypoints without wasting context window tokens.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

IGNORE_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".svelte-kit",
    "coverage",
    "target",
    ".idea",
    ".vscode",
}

ENTRYPOINT_NAMES = {
    "main.py",
    "app.py",
    "server.py",
    "manage.py",
    "wsgi.py",
    "asgi.py",
    "index.ts",
    "index.tsx",
    "index.js",
    "main.ts",
    "main.tsx",
    "app.tsx",
    "layout.tsx",
    "page.tsx",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "Makefile",
    "AGENTS.md",
}


def _parse_package_json(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    deps = list((data.get("dependencies") or {}).keys())
    dev_deps = list((data.get("devDependencies") or {}).keys())
    scripts = list((data.get("scripts") or {}).keys())
    return {
        "name": data.get("name", ""),
        "dependencies": deps[:30],
        "devDependencies": dev_deps[:20],
        "scripts": scripts[:15],
    }


def _parse_requirements(path: Path) -> List[str]:
    pkgs: List[str] = []
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            clean = line.strip()
            if not clean or clean.startswith("#") or clean.startswith("-"):
                continue
            name = re.split(r"[=<>!~;\[\s]", clean, maxsplit=1)[0].strip()
            if name:
                pkgs.append(name)
    except OSError:
        pass
    return pkgs[:30]


def _detect_stack(root: Path, pkg_info: Dict[str, Any], py_deps: List[str], files_seen: Set[str]) -> List[str]:
    stack: List[str] = []
    all_js = {d.lower() for d in pkg_info.get("dependencies", []) + pkg_info.get("devDependencies", [])}
    all_py = {d.lower() for d in py_deps}

    if (root / "package.json").exists():
        stack.append("Node.js")
    if "typescript" in all_js or any(f.endswith(".ts") or f.endswith(".tsx") for f in files_seen):
        stack.append("TypeScript")
    if "next" in all_js:
        stack.append("Next.js")
    if "react" in all_js:
        stack.append("React")
    if "vite" in all_js:
        stack.append("Vite")
    if "vue" in all_js:
        stack.append("Vue")
    if "svelte" in all_js:
        stack.append("Svelte")
    if "tailwindcss" in all_js:
        stack.append("Tailwind CSS")
    if "express" in all_js:
        stack.append("Express")
    if "@nestjs/core" in all_js:
        stack.append("NestJS")
    if "prisma" in all_js or "@prisma/client" in all_js:
        stack.append("Prisma")

    if any(f.endswith(".py") for f in files_seen) or (root / "pyproject.toml").exists() or (root / "requirements.txt").exists():
        stack.append("Python")
    if "fastapi" in all_py:
        stack.append("FastAPI")
    if "django" in all_py:
        stack.append("Django")
    if "flask" in all_py:
        stack.append("Flask")
    if "sqlalchemy" in all_py or "sqlmodel" in all_py:
        stack.append("SQLAlchemy/SQLModel")
    if "pytest" in all_py:
        stack.append("pytest")

    if (root / "Dockerfile").exists() or (root / "docker-compose.yml").exists() or (root / "docker-compose.yaml").exists():
        stack.append("Docker")
    if (root / ".github" / "workflows").exists():
        stack.append("GitHub Actions")
    if (root / "go.mod").exists():
        stack.append("Go")
    if (root / "Cargo.toml").exists():
        stack.append("Rust")

    return stack


def _build_tree(root: Path, max_depth: int = 3, max_entries: int = 120) -> List[str]:
    lines: List[str] = []
    count = 0

    def walk(current: Path, depth: int, prefix: str) -> None:
        nonlocal count
        if depth > max_depth or count >= max_entries:
            return
        try:
            entries = sorted(
                current.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower()),
            )
        except OSError:
            return
        filtered = [e for e in entries if e.name not in IGNORE_DIRS]
        for entry in filtered:
            if count >= max_entries:
                lines.append(f"{prefix}... (truncated)")
                return
            marker = "/" if entry.is_dir() else ""
            lines.append(f"{prefix}{entry.name}{marker}")
            count += 1
            if entry.is_dir():
                walk(entry, depth + 1, prefix + "  ")

    walk(root, 1, "")
    return lines


def scan_project(target_dir: str | Path, max_depth: int = 3, max_entries: int = 120) -> Dict[str, Any]:
    root = Path(target_dir).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Directory does not exist: {root}")

    files_seen: Set[str] = set()
    entrypoints: List[str] = []
    ext_counts: Dict[str, int] = {}
    total_files = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
        rel_dir = Path(dirpath).relative_to(root)
        for fname in filenames:
            total_files += 1
            rel = str(rel_dir / fname).replace("\\", "/") if str(rel_dir) != "." else fname
            files_seen.add(rel)
            ext = Path(fname).suffix.lower() or "(no-ext)"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1
            if fname in ENTRYPOINT_NAMES or rel in ENTRYPOINT_NAMES:
                entrypoints.append(rel)

    pkg_info = _parse_package_json(root / "package.json") if (root / "package.json").exists() else {}
    py_deps: List[str] = []
    if (root / "requirements.txt").exists():
        py_deps.extend(_parse_requirements(root / "requirements.txt"))
    if (root / "pyproject.toml").exists():
        text = (root / "pyproject.toml").read_text(encoding="utf-8", errors="replace")
        for m in re.findall(r'"([a-zA-Z0-9_-]+)(?:[=<>!~\[]|")', text):
            if m.lower() not in {"python", "readme", "license"} and m not in py_deps:
                py_deps.append(m)
        py_deps = py_deps[:30]

    stack = _detect_stack(root, pkg_info, py_deps, files_seen)
    top_exts = dict(sorted(ext_counts.items(), key=lambda kv: -kv[1])[:10])

    return {
        "project_name": root.name,
        "root_path": str(root),
        "total_files": total_files,
        "tech_stack": stack,
        "entrypoints": sorted(set(entrypoints))[:25],
        "dependencies": {
            "javascript": pkg_info.get("dependencies", []),
            "javascript_dev": pkg_info.get("devDependencies", []),
            "scripts": pkg_info.get("scripts", []),
            "python": py_deps,
        },
        "file_types": top_exts,
        "tree": _build_tree(root, max_depth=max_depth, max_entries=max_entries),
    }


def format_markdown(report: Dict[str, Any]) -> str:
    lines = [
        f"# Project Scan: {report['project_name']}",
        f"- **Path**: `{report['root_path']}`",
        f"- **Files**: {report['total_files']}",
        f"- **Tech Stack**: {', '.join(report['tech_stack']) or 'Unknown'}",
        f"- **Entrypoints**: {', '.join(f'`{e}`' for e in report['entrypoints'][:12]) or 'None detected'}",
        "",
        "## Directory Tree",
        "```text",
        *report["tree"],
        "```",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Token-frugal project scanner for AI agents")
    parser.add_argument("path", nargs="?", default=".", help="Project root directory")
    parser.add_argument("--max-depth", type=int, default=3)
    parser.add_argument("--max-entries", type=int, default=120)
    parser.add_argument("--json", dest="as_json", action="store_true")
    args = parser.parse_args(argv)

    report = scan_project(args.path, max_depth=args.max_depth, max_entries=args.max_entries)
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(format_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())

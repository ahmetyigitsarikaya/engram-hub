#!/usr/bin/env python3
"""
Architecture & Module Dependency Graph Auditor (Python, JS/TS, Go, Rust).

Builds an internal import graph to detect circular dependencies, high fan-out
"god files", and optional custom layer rules defined in `.engram-rules.json`.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.audit_schema import (
    add_common_cli_args,
    build_report,
    emit_report,
    iter_target_files,
    make_finding,
    should_fail,
)

JS_IMPORT_RE = re.compile(r"""(?:import\s+.*?\s+from\s+|require\s*\()\s*['"](\.[^'"]+)['"]""")
GO_IMPORT_RE = re.compile(r"""^\s*(?:[a-zA-Z_]\w*\s+)?"([^"]+)"\s*$""", re.MULTILINE)
RS_USE_RE = re.compile(r"""\b(?:use|mod)\s+(?:crate::)?([a-zA-Z0-9_]+)""")


def _extract_py_imports(text: str) -> Set[str]:
    mods: Set[str] = set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return mods
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mods.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    return mods


def _find_cycles(graph: Dict[str, Set[str]]) -> List[List[str]]:
    visited: Set[str] = set()
    stack: List[str] = []
    in_stack: Set[str] = set()
    cycles: List[List[str]] = []
    seen_cycle_keys: Set[tuple[str, ...]] = set()

    def dfs(u: str) -> None:
        visited.add(u)
        stack.append(u)
        in_stack.add(u)
        for v in sorted(graph.get(u, ())):
            if v not in visited:
                dfs(v)
            elif v in in_stack:
                idx = stack.index(v)
                cyc = stack[idx:] + [v]
                key = tuple(sorted(set(cyc)))
                if key not in seen_cycle_keys:
                    seen_cycle_keys.add(key)
                    cycles.append(cyc)
        stack.pop()
        in_stack.discard(u)

    for node in sorted(graph.keys()):
        if node not in visited:
            dfs(node)
    return cycles


def _collect_imports(
    root: Path,
) -> tuple[Dict[str, str], Dict[str, str], Dict[str, Set[str]], Set[str]]:
    py_mod_to_rel: Dict[str, str] = {}
    js_stem_to_rel: Dict[str, str] = {}
    raw_imports: Dict[str, Set[str]] = {}
    rels: Set[str] = set()

    for fp, rel in iter_target_files(root, extensions={".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs"}):
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rels.add(rel)
        ext = fp.suffix.lower()
        if ext == ".py":
            mod = rel.removesuffix(".py").replace("/", ".")
            if mod.endswith(".__init__"):
                mod = mod[: -len(".__init__")]
            py_mod_to_rel[mod] = rel
            raw_imports[rel] = _extract_py_imports(text)
        elif ext in {".js", ".jsx", ".ts", ".tsx"}:
            js_stem_to_rel[rel.rsplit(".", 1)[0]] = rel
            raw_imports[rel] = set(JS_IMPORT_RE.findall(text))
        elif ext == ".go":
            raw_imports[rel] = set(GO_IMPORT_RE.findall(text))
        elif ext == ".rs":
            raw_imports[rel] = set(RS_USE_RE.findall(text))
    return py_mod_to_rel, js_stem_to_rel, raw_imports, rels


def _resolve_js_import(base_dir: Path, imp: str) -> str:
    norm = Path((base_dir / imp).as_posix())
    parts: List[str] = []
    for p in norm.parts:
        if p == ".." and parts:
            parts.pop()
        elif p not in (".", ".."):
            parts.append(p)
    return "/".join(parts)


def _check_layer_boundaries(root: Path, graph: Dict[str, Set[str]]) -> List[Dict[str, Any]]:
    rules_file = root / ".engram-rules.json"
    if not rules_file.exists():
        return []
    findings: List[Dict[str, Any]] = []
    try:
        rules = json.loads(rules_file.read_text(encoding="utf-8-sig"))
    except Exception:
        return findings

    for rule in rules.get("forbidden_imports", []):
        src_pref, dst_pref = rule.get("from", ""), rule.get("to", "")
        if not src_pref or not dst_pref:
            continue
        for src, targets in graph.items():
            if not src.startswith(src_pref):
                continue
            for dst in targets:
                if dst.startswith(dst_pref):
                    findings.append(make_finding(
                        fid="ARCH-003", severity="high", category="architecture", file=src, line=1,
                        rule="LAYER_BOUNDARY_VIOLATION",
                        message=f"Layer violation: `{src}` must not import `{dst}`.",
                        suggestion="Invert the dependency using an interface or move shared contract down.",
                    ))
    return findings


def audit_architecture_deps(target: str | Path) -> Dict[str, Any]:
    root = Path(target).expanduser().resolve()
    findings: List[Dict[str, Any]] = []
    py_mod_to_rel, js_stem_to_rel, raw_imports, rels = _collect_imports(root)

    graph: Dict[str, Set[str]] = {rel: set() for rel in rels}
    for rel, imps in raw_imports.items():
        if len(imps) >= 25:
            findings.append(make_finding(
                fid="ARCH-001", severity="medium", category="architecture", file=rel, line=1,
                rule="GOD_MODULE_HIGH_FANOUT",
                message=f"Module `{rel}` imports {len(imps)} dependencies (high coupling / god-file risk).",
                suggestion="Split responsibilities into smaller cohesive modules with narrower interfaces.",
            ))
        if rel.endswith(".py"):
            graph[rel].update(py_mod_to_rel[imp] for imp in imps if imp in py_mod_to_rel and py_mod_to_rel[imp] != rel)
        elif rel.endswith((".js", ".jsx", ".ts", ".tsx")):
            base_dir = Path(rel).parent
            for imp in imps:
                cand = _resolve_js_import(base_dir, imp)
                if cand in js_stem_to_rel and js_stem_to_rel[cand] != rel:
                    graph[rel].add(js_stem_to_rel[cand])

    for cyc in _find_cycles(graph):
        findings.append(make_finding(
            fid="ARCH-002", severity="high", category="architecture", file=cyc[0], line=1,
            rule="CIRCULAR_DEPENDENCY",
            message=f"Circular module dependency detected: {' -> '.join(cyc)}",
            suggestion="Extract shared types/interfaces into a lower-level module to break the cycle.",
        ))

    findings.extend(_check_layer_boundaries(root, graph))
    return build_report(tool="architecture_dep_auditor", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Module dependency & circular import auditor")
    add_common_cli_args(p)
    args = p.parse_args(argv)

    rep = audit_architecture_deps(args.target)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

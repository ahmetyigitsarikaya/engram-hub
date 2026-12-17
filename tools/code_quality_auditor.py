#!/usr/bin/env python3
"""
Multi-Language Code Quality Auditor.

Checks: oversized files/functions, deep nesting, approximate cyclomatic
complexity, empty except/catch blocks, leftover debug logs (console.log,
var_dump), piled TODO/FIXME/HACK markers, and simple duplicated code blocks.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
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

QUALITY_EXTS: Set[str] = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".php", ".c", ".cpp", ".cs"}
BRANCH_RE = re.compile(r"\b(?:if|elif|else\s+if|for|while|case|catch|&&|\|\|)\b")
TODO_RE = re.compile(r"\b(?:TODO|FIXME|HACK|XXX)\b")
DEBUG_RE = re.compile(r"\b(?:console\.log\s*\(|var_dump\s*\(|dd\s*\(|debugger;)")
EMPTY_CATCH_RE = re.compile(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}")


_CONTROL_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)
if hasattr(ast, "Match"):
    _CONTROL_NODES = _CONTROL_NODES + (ast.Match,)  # type: ignore[assignment]


def _find_deep_control_nesting(node: ast.AST, depth: int = 0) -> tuple[int, int]:
    """Return (max_control_depth, first_deep_lineno) inside a Python AST node (flat elif chains stay same depth)."""
    max_d = depth
    deep_line = 0
    is_elif_parent = (
        isinstance(node, ast.If)
        and len(node.orelse) == 1
        and isinstance(node.orelse[0], ast.If)
    )
    elif_child = node.orelse[0] if is_elif_parent else None
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if child is elif_child:
            next_d = depth
        else:
            next_d = depth + 1 if isinstance(child, _CONTROL_NODES) else depth
        if next_d >= 6 and deep_line == 0:
            deep_line = getattr(child, "lineno", 0) or 0
        sub_d, sub_ln = _find_deep_control_nesting(child, next_d)
        if sub_d > max_d:
            max_d = sub_d
        if deep_line == 0 and sub_ln:
            deep_line = sub_ln
    return max_d, deep_line


def _audit_python_ast(rel: str, text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError:
        return out

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno) or node.lineno
            length = end - node.lineno + 1
            if length > 120:
                out.append(make_finding(
                    fid="QUAL-001", severity="medium", category="quality", file=rel, line=node.lineno,
                    rule="OVERSIZED_FUNCTION",
                    message=f"Function `{node.name}` is {length} lines long (>120).",
                    suggestion="Extract cohesive helper functions to improve readability and testability.",
                ))
            cc = 1 + sum(
                1 for sub in ast.walk(node)
                if isinstance(sub, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.With))
            )
            if cc > 20:
                out.append(make_finding(
                    fid="QUAL-002", severity="medium", category="quality", file=rel, line=node.lineno,
                    rule="HIGH_CYCLOMATIC_COMPLEXITY",
                    message=f"Function `{node.name}` has high cyclomatic complexity (~{cc}).",
                    suggestion="Flatten control flow with guard clauses or split into smaller units.",
                ))
            max_nest, nest_line = _find_deep_control_nesting(node, 0)
            if max_nest >= 6:
                out.append(make_finding(
                    fid="QUAL-006", severity="low", category="quality", file=rel, line=nest_line or node.lineno,
                    rule="DEEP_NESTING",
                    message=f"Function `{node.name}` has deeply nested control flow (depth {max_nest} >= 6).",
                    suggestion="Invert conditions using early returns (guard clauses) or extract a helper.",
                ))
        elif isinstance(node, ast.ExceptHandler):
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass) and node.type is None:
                out.append(make_finding(
                    fid="QUAL-003", severity="high", category="quality", file=rel, line=node.lineno,
                    rule="BARE_EMPTY_EXCEPT",
                    message="Bare `except: pass` swallows all exceptions including KeyboardInterrupt.",
                    suggestion="Catch specific exception types and log or handle explicitly.",
                ))
    return out


def audit_code_quality(target: str | Path) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    dup_blocks: Dict[str, tuple[str, int]] = {}

    for fp, rel in iter_target_files(target, extensions=QUALITY_EXTS):
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        if len(lines) > 800:
            findings.append(make_finding(
                fid="QUAL-004", severity="low", category="quality", file=rel, line=1,
                rule="OVERSIZED_FILE", message=f"File has {len(lines)} lines (>800).",
                suggestion="Consider splitting into smaller cohesive modules.",
            ))

        if fp.suffix.lower() == ".py":
            findings.extend(_audit_python_ast(rel, text))

        todo_count = 0
        is_python = fp.suffix.lower() == ".py"
        brace_depth = 0
        deep_brace_reported = False
        for ln, line in enumerate(lines, 1):
            if TODO_RE.search(line):
                todo_count += 1
            if fp.suffix.lower() in {".js", ".jsx", ".ts", ".tsx", ".php"} and DEBUG_RE.search(line):
                findings.append(make_finding(
                    fid="QUAL-005", severity="low", category="quality", file=rel, line=ln,
                    rule="LEFTOVER_DEBUG_LOG", message="Leftover debug call (`console.log` / `var_dump` / `debugger`).",
                    suggestion="Remove debug statements or route through structured logging.", snippet=line.strip(),
                ))
            if not is_python:
                stripped = line.strip()
                if not stripped.startswith(("//", "/*", "*")):
                    brace_depth = max(0, brace_depth + stripped.count("{") - stripped.count("}"))
                    if brace_depth >= 7 and not deep_brace_reported and re.match(r"^(?:if|for|while|switch|try)\b", stripped):
                        deep_brace_reported = True
                        findings.append(make_finding(
                            fid="QUAL-006", severity="low", category="quality", file=rel, line=ln,
                            rule="DEEP_NESTING", message=f"Deeply nested control block (brace depth {brace_depth}).",
                            suggestion="Invert conditions using early returns (guard clauses).", snippet=stripped,
                        ))

        if todo_count >= 5:
            findings.append(make_finding(
                fid="QUAL-007", severity="info", category="quality", file=rel, line=1,
                rule="TODO_ACCUMULATION", message=f"File contains {todo_count} TODO/FIXME/HACK markers.",
                suggestion="Resolve or convert long-standing TODOs into tracked issues.",
            ))

        if fp.suffix.lower() in {".js", ".jsx", ".ts", ".tsx", ".php", ".cs"} and EMPTY_CATCH_RE.search(text):
            findings.append(make_finding(
                fid="QUAL-008", severity="medium", category="quality", file=rel, line=1,
                rule="EMPTY_CATCH_BLOCK", message="Empty `catch {}` block silently swallows errors.",
                suggestion="Log, wrap, or explicitly document intentional error suppression.",
            ))

        # Simple 8-line normalized block duplication check (skip tests & import boilerplate)
        if not rel.startswith("tests/"):
            norm_lines = [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith(("#", "//", "*"))]
            for i in range(0, len(norm_lines) - 8, 8):
                slice_lines = norm_lines[i : i + 8]
                import_like = sum(
                    1 for s in slice_lines
                    if s.startswith(("import ", "from ", "REPO_ROOT", "sys.path", "if str(REPO_ROOT)"))
                )
                if import_like >= 4:
                    continue
                chunk = "\n".join(slice_lines)
                if len(chunk) < 160:
                    continue
                digest = hashlib.sha256(chunk.encode("utf-8")).hexdigest()[:16]
                if digest in dup_blocks and dup_blocks[digest][0] != rel:
                    other_file, other_ln = dup_blocks[digest]
                    findings.append(make_finding(
                        fid="QUAL-009", severity="info", category="quality", file=rel, line=i + 1,
                        rule="DUPLICATE_CODE_BLOCK",
                        message=f"8-line code block duplicates `{other_file}` (~line {other_ln}).",
                        suggestion="Extract shared helper if logic represents the same domain concept.",
                    ))
                    break
                dup_blocks.setdefault(digest, (rel, i + 1))

    return build_report(tool="code_quality_auditor", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Multi-language code quality auditor")
    add_common_cli_args(p)
    args = p.parse_args(argv)

    rep = audit_code_quality(args.target)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

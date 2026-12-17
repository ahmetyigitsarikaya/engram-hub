#!/usr/bin/env python3
"""
Multi-Language Static Security Auditor (SAST) across Python, JS/TS, PHP, Go,
Rust, C/C++, and C#. Pure Python stdlib (AST for Python + curated patterns).
"""

from __future__ import annotations

import argparse
import ast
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

CODE_EXTS: Set[str] = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".php", ".go", ".rs", ".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".cs",
}

REGEX_RULES = [
    # SQL string concatenation / interpolation (requires actual SQL clause inside string literal)
    ("SAST-001", "critical", "SQL_INJECTION_CONCAT", {".py", ".js", ".ts", ".php", ".go", ".cs"},
     re.compile(r"""(?i)(?:f["']|["'])\s*(?:SELECT\b[^\n;]{0,60}\bFROM\b|INSERT\s+INTO\b|UPDATE\s+\w+\s+SET\b|DELETE\s+FROM\b)[^\n;]{0,80}(?:\+\s*[a-zA-Z_$]|\{[^\}]+\}|\$\{[^\}]+\}|\.\s*\$_(?:GET|POST|REQUEST))"""),
     "Potential SQL injection via dynamic string concatenation/interpolation.",
     "Use parameterized queries / prepared statements instead of string interpolation."),
    # Command injection / eval in JS/TS/PHP/C#
    ("SAST-002", "critical", "DANGEROUS_EVAL_OR_SHELL", {".js", ".jsx", ".ts", ".tsx", ".php"},
     re.compile(r"\b(?:eval\s*\(|new\s+Function\s*\(|shell_exec\s*\(|passthru\s*\(|proc_open\s*\()"),
     "Dynamic code evaluation or shell execution sink detected.",
     "Eliminate eval/shell_exec or validate inputs strictly against an allowlist."),
    # Unsafe deserialization
    ("SAST-003", "critical", "UNSAFE_DESERIALIZATION", {".py", ".php", ".cs"},
     re.compile(r"\b(?:pickle\.loads?\s*\(|yaml\.load\s*\([^)]*\)(?!.*SafeLoader)|unserialize\s*\(|BinaryFormatter\b)"),
     "Unsafe deserialization API detected (potential RCE).",
     "Use json, yaml.safe_load, or schema-validated serializers."),
    # Weak crypto / hash
    ("SAST-004", "medium", "WEAK_HASH_CRYPTO", CODE_EXTS,
     re.compile(r"\b(?:hashlib\.md5|hashlib\.sha1|crypto\.createHash\(\s*['\"](?:md5|sha1)['\"]|\bmd5\s*\(|\bsha1\s*\(|MD5\.Create|SHA1\.Create)\b"),
     "Weak cryptographic hash (MD5/SHA1) detected.",
     "Use SHA-256/SHA-3 for integrity and Argon2id/bcrypt for passwords."),
    # TLS verification disabled
    ("SAST-005", "high", "TLS_VERIFY_DISABLED", CODE_EXTS,
     re.compile(r"(?:verify\s*=\s*False\b|InsecureSkipVerify\s*:\s*true|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0|CURLOPT_SSL_VERIFYPEER\s*,\s*(?:false|0))"),
     "TLS certificate verification is explicitly disabled (MITM risk).",
     "Enable TLS verification and configure trusted CA certificates properly."),
    # XSS sinks
    ("SAST-006", "high", "XSS_UNSAFE_HTML_SINK", {".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte"},
     re.compile(r"(?:dangerouslySetInnerHTML|\.innerHTML\s*=|\bv-html\s*=|document\.write\s*\()"),
     "Raw HTML injection sink detected (XSS risk if fed untrusted data).",
     "Render escaped text or sanitize HTML with DOMPurify before injection."),
    # C/C++ unsafe buffer functions
    ("SAST-007", "critical", "CPP_UNSAFE_BUFFER_API", {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"},
     re.compile(r"\b(?:gets|strcpy|strcat|sprintf|vsprintf)\s*\("),
     "Unsafe unbounded C buffer function detected (buffer overflow risk).",
     "Use std::string, std::format, snprintf, or strncpy/strlcpy with explicit bounds."),
    # Rust unsafe block inventory
    ("SAST-008", "info", "RUST_UNSAFE_BLOCK", {".rs"},
     re.compile(r"\bunsafe\s*(?:\{|fn\b)"),
     "Rust `unsafe` block/function detected — verify `// SAFETY:` proof accompanies it.",
     "Keep unsafe surface minimal and document all memory/aliasing invariants."),
    # Path traversal via unvalidated request path
    ("SAST-009", "high", "PATH_TRAVERSAL_RISK", {".py", ".js", ".ts", ".php", ".go"},
     re.compile(r"""(?:send_file|readFile|readFileSync|file_get_contents|include|require)\s*\([^)]*(?:req\.|request\.|\$_GET|\$_POST)"""),
     "Direct file access using request input without visible canonicalization.",
     "Resolve canonical paths and verify `target.is_relative_to(allowed_root)`."),
]


def _resolve_py_call(func: ast.AST) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        p = _resolve_py_call(func.value)
        return f"{p}.{func.attr}" if p else func.attr
    return ""


def _scan_python_ast(rel: str, text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError:
        return out
    lines = text.splitlines()

    def snip(ln: int) -> str:
        return lines[ln - 1].strip()[:130] if 1 <= ln <= len(lines) else ""

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        ln = getattr(node, "lineno", 1)
        if "nosec" in snip(ln).lower():
            continue
        name = _resolve_py_call(node.func)
        if name in {"eval", "exec"}:
            out.append(make_finding(
                fid="SAST-PY01", severity="critical", category="security", file=rel, line=ln,
                rule="PY_EVAL_EXEC", message=f"Dangerous `{name}()` call detected.",
                suggestion="Replace dynamic execution with safe parsing (ast.literal_eval / json).",
                snippet=snip(ln),
            ))
        elif name in {"os.system", "os.popen"}:
            out.append(make_finding(
                fid="SAST-PY02", severity="high", category="security", file=rel, line=ln,
                rule="PY_OS_SYSTEM", message=f"Shell command call `{name}()` detected.",
                suggestion="Use `subprocess.run([...], shell=False)` with an explicit argument list.",
                snippet=snip(ln),
            ))
        elif name.startswith("subprocess."):
            if any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True for k in node.keywords):
                out.append(make_finding(
                    fid="SAST-PY03", severity="critical", category="security", file=rel, line=ln,
                    rule="PY_SUBPROCESS_SHELL_TRUE", message=f"`{name}(..., shell=True)` enables shell injection.",
                    suggestion="Pass an argv list with `shell=False`.",
                    snippet=snip(ln),
                ))
    return out


def audit_security_code(target: str | Path, *, skip_tests: bool = False) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    for fp, rel in iter_target_files(target, extensions=CODE_EXTS):
        if skip_tests and (rel.startswith("tests/") or "/tests/" in rel or fp.name.startswith("test_")):
            continue
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        ext = fp.suffix.lower()
        if ext == ".py":
            findings.extend(_scan_python_ast(rel, text))

        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith(("#", "//", "/*", "*")) or "re.compile(" in stripped:
                continue
            if "nosec" in stripped.lower() or "sast:ignore" in stripped.lower():
                continue
            for fid, sev, rule, exts, pat, msg, sug in REGEX_RULES:
                if ext in exts and pat.search(line):
                    findings.append(
                        make_finding(
                            fid=fid, severity=sev, category="security", file=rel, line=lineno,
                            rule=rule, message=msg, suggestion=sug, snippet=stripped[:130],
                        )
                    )
    return build_report(tool="security_code_auditor", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Multi-language static SAST code auditor")
    add_common_cli_args(p)
    args = p.parse_args(argv)

    rep = audit_security_code(args.target)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

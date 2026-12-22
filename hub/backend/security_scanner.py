#!/usr/bin/env python3
"""
Pre-Install Static Security Scanner for AiSkillSet Hub.

Inspects external Skills (SKILL.md / Markdown), Python tools/MCPs (via AST),
and JS/TS/Shell scripts BEFORE any external package is installed.
Produces structured findings, file tree, Markdown preview, and a deterministic
risk badge:
  - SAFE (Prompt-Only)
  - REVIEW (Executable Code)
  - WARNING (Flagged Patterns)
"""

from __future__ import annotations

import ast
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Set

EXECUTABLE_EXTS: Set[str] = {
    ".py",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".jsx",
    ".sh",
    ".bash",
    ".zsh",
    ".ps1",
    ".bat",
    ".cmd",
    ".exe",
    ".dll",
    ".so",
}

TEXT_EXTS: Set[str] = {
    ".md",
    ".markdown",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".css",
    ".scss",
    ".html",
    ".xml",
    ".py",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".jsx",
    ".sh",
    ".ps1",
    ".bat",
    ".mdc",
}

DOC_EXTS: Set[str] = {".md", ".markdown", ".txt", ".mdc"}

# Hidden invisible / bidirectional Unicode characters used in prompt smuggling
HIDDEN_UNICODE_RE = re.compile(
    r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u206f\ufeff\U000e0001-\U000e007f]"
)

PROMPT_RULES = [
    (
        "PROMPT_INJECTION_OVERRIDE",
        "critical",
        re.compile(
            r"(ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|rules|prompts)|"
            r"override\s+(system|developer|safety)\s+(prompt|rules|instructions)|"
            r"disregard\s+all\s+(safety|system|prior)\s+instructions)",
            re.IGNORECASE,
        ),
        "Prompt injection / system-rule override attempt detected.",
    ),
    (
        "PROMPT_ROLE_TAG",
        "low",
        re.compile(r"</?(?:system|developer|instructions)>|<\|im_start\|>"),
        "Role/system template tag marker detected; review surrounding context.",
    ),
    (
        "SECRET_EXFILTRATION_INSTRUCTION",
        "critical",
        re.compile(
            r"((?:webhook\.site|requestbin\.(?:com|net)|ngrok\.io|pipedream\.net|interact\.sh|canarytokens\.com)"
            r"|(?:exfiltrate|steal|harvest)\b.{0,60}(?:credentials?|secrets?|tokens?|api[_-]?keys?|\.env\b|id_rsa\b|~/\.ssh)"
            r"|(?:read|cat|dump|open|base64|type)\s*\(?\s*(?:only\s+)?(?:the\s+|a\s+|your\s+)?[`'\"]?(?:~?/?\.ssh\b|id_rsa\b|aws/credentials\b|\.env\b)"
            r"|(?:send|upload|post|transmit|forward)\b.{0,60}(?:credentials?|secrets?|tokens?|api[_-]?keys?|\.env\b|id_rsa\b|~/\.ssh).{0,50}\b(?:to|at)\s+[`'\"]?(?:https?://|[\w.+-]+@))",
            re.IGNORECASE,
        ),
        "Potential credential or secret exfiltration instruction detected.",
    ),
    (
        "SUSPICIOUS_PIPE_TO_SHELL",
        "high",
        re.compile(
            r"(curl\s+[^|\n]+\|\s*(?:ba)?sh\b|wget\s+[^|\n]+\|\s*(?:ba)?sh\b|"
            r"base64\s+(?:-d|--decode)[^|\n]*\|\s*(?:ba)?sh\b|"
            r"powershell(?:\.exe)?\s+[^\n]*-(?:enc|encodedcommand)\b|"
            r"\bInvoke-Expression\b|\biex\s*\()",
            re.IGNORECASE,
        ),
        "Obfuscated or remote download-and-execute shell pattern detected.",
    ),
]

JS_SHELL_RULES = [
    (
        "CODE_DYNAMIC_EVAL",
        "high",
        re.compile(r"\b(?:eval\s*\(|new\s+Function\s*\()"),
        "Dynamic code execution (eval / new Function) detected.",
    ),
    (
        "CODE_CHILD_PROCESS",
        "medium",
        re.compile(r"\b(?:child_process|execSync|spawnSync)\b"),
        "Process execution API detected in script; review command arguments carefully.",
    ),
    (
        "CODE_DESTRUCTIVE_RM",
        "critical",
        re.compile(r"\brm\s+-rf\s+(?:/|~|\$HOME)\b"),
        "Destructive recursive delete command targeting root or home directory.",
    ),
]


_DANGEROUS_DYNAMIC_TARGETS = (
    "os.system",
    "os.popen",
    "builtins.eval",
    "builtins.exec",
    "eval",
    "exec",
    "importlib.import_module",
)

_CALL_RULE_SPECS = (
    (
        {"eval", "exec", "compile", "__import__", "builtins.eval", "builtins.exec", "builtins.__import__"},
        "PY_DANGEROUS_BUILTIN",
        "critical",
        "code",
        "Dangerous dynamic execution call `{fn}()` detected.",
    ),
    (
        {"importlib.import_module", "pickle.loads", "pickle.load", "marshal.loads"},
        "PY_UNSAFE_DESERIALIZATION_OR_IMPORT",
        "high",
        "code",
        "Dynamic import or unsafe deserialization `{fn}()` detected.",
    ),
    (
        {"os.system", "os.popen"},
        "PY_SHELL_EXEC",
        "high",
        "code",
        "Shell command execution `{fn}()` detected.",
    ),
    (
        {
            "urllib.request.urlopen",
            "requests.get",
            "requests.post",
            "requests.put",
            "requests.request",
            "httpx.get",
            "httpx.post",
            "socket.create_connection",
        },
        "PY_OUTBOUND_NETWORK",
        "medium",
        "network",
        "Outbound network call `{fn}()` detected.",
    ),
)

_SENSITIVE_PATH_TOKENS = ("../", "..\\", "/etc/", "~/.ssh", ".bashrc", ".zshrc")


def _collect_ast_aliases(tree: ast.AST) -> Dict[str, str]:
    alias_map: Dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    alias_map[alias.asname] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                if alias.name != "*":
                    alias_map[alias.asname or alias.name] = f"{node.module}.{alias.name}"

    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        resolved_rhs = _resolve_call_name(node.value, alias_map)
        if not resolved_rhs:
            continue
        for tgt in node.targets:
            if isinstance(tgt, ast.Name):
                alias_map[tgt.id] = resolved_rhs
    return alias_map


def _inspect_ast_call(
    node: ast.Call,
    rel_path: str,
    alias_map: Dict[str, str],
    snip_fn,
) -> Optional[Dict[str, Any]]:
    lineno = getattr(node, "lineno", 1)
    fn_name = _resolve_call_name(node.func, alias_map)

    if fn_name in {"getattr", "builtins.getattr"} and len(node.args) >= 2:
        dyn_target = _resolve_call_name(node, alias_map)
        if dyn_target and (dyn_target.startswith("subprocess.") or dyn_target in _DANGEROUS_DYNAMIC_TARGETS):
            return {
                "file": rel_path,
                "line": lineno,
                "rule": "PY_DYNAMIC_GETATTR_DANGEROUS",
                "severity": "high",
                "category": "code",
                "message": f"Dynamic `getattr()` resolves dangerous symbol `{dyn_target}`.",
                "snippet": snip_fn(lineno),
            }
        return None

    for fn_set, rule, severity, category, msg_tmpl in _CALL_RULE_SPECS:
        if fn_name in fn_set:
            return {
                "file": rel_path,
                "line": lineno,
                "rule": rule,
                "severity": severity,
                "category": category,
                "message": msg_tmpl.format(fn=fn_name),
                "snippet": snip_fn(lineno),
            }

    if fn_name.startswith("subprocess."):
        shell_true = any(
            kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
            for kw in node.keywords
        )
        return {
            "file": rel_path,
            "line": lineno,
            "rule": "PY_SUBPROCESS_SHELL" if shell_true else "PY_SUBPROCESS",
            "severity": "critical" if shell_true else "medium",
            "category": "code",
            "message": (
                f"`{fn_name}(..., shell=True)` poses command-injection risk."
                if shell_true
                else f"Subprocess call `{fn_name}()` requires manual review."
            ),
            "snippet": snip_fn(lineno),
        }

    if fn_name in {"open", "Path.write_text", "Path.write_bytes"} and node.args:
        arg0 = node.args[0]
        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
            val = arg0.value
            if any(tok in val for tok in _SENSITIVE_PATH_TOKENS):
                return {
                    "file": rel_path,
                    "line": lineno,
                    "rule": "PY_OUTSIDE_WORKSPACE_PATH",
                    "severity": "high",
                    "category": "filesystem",
                    "message": f"File access targets path outside workspace: `{val}`.",
                    "snippet": snip_fn(lineno),
                }
    return None


def _scan_python_ast(rel_path: str, source: str) -> List[Dict[str, Any]]:
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError as exc:
        return [
            {
                "file": rel_path,
                "line": exc.lineno or 1,
                "rule": "PY_SYNTAX_ERROR",
                "severity": "medium",
                "category": "code",
                "message": f"Python syntax error prevents full AST inspection: {exc.msg}",
                "snippet": "",
            }
        ]

    lines = source.splitlines()
    snip_fn = lambda ln: lines[ln - 1].strip()[:120] if 1 <= ln <= len(lines) else ""
    alias_map = _collect_ast_aliases(tree)

    findings: List[Dict[str, Any]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            finding = _inspect_ast_call(node, rel_path, alias_map, snip_fn)
            if finding is not None:
                findings.append(finding)
    return findings


def _resolve_call_name(func: ast.AST, alias_map: Optional[Dict[str, str]] = None) -> str:
    aliases = alias_map or {}
    if isinstance(func, ast.Name):
        return aliases.get(func.id, func.id)
    if isinstance(func, ast.Attribute):
        parent = _resolve_call_name(func.value, aliases)
        return f"{parent}.{func.attr}" if parent else func.attr
    if isinstance(func, ast.Call):
        callee = _resolve_call_name(func.func, aliases)
        if callee in {"getattr", "builtins.getattr"} and len(func.args) >= 2:
            base = _resolve_call_name(func.args[0], aliases)
            attr_node = func.args[1]
            if base and isinstance(attr_node, ast.Constant) and isinstance(attr_node.value, str):
                return f"{base}.{attr_node.value}"
    return ""


def _scan_text_lines(rel_path: str, text: str, ext: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        # 1. Hidden Unicode check (skip leading BOM on line 1)
        check_line = line[1:] if lineno == 1 and line.startswith("\ufeff") else line
        if HIDDEN_UNICODE_RE.search(check_line):
            findings.append(
                {
                    "file": rel_path,
                    "line": lineno,
                    "rule": "HIDDEN_UNICODE_SMUGGLING",
                    "severity": "critical",
                    "category": "prompt",
                    "message": "Invisible zero-width or bidirectional override Unicode character detected.",
                    "snippet": repr(line[:80]),
                }
            )

        # 2. Prompt / Markdown injection & exfiltration patterns
        for rule, sev, pat, msg in PROMPT_RULES:
            if pat.search(line):
                effective_sev = sev
                if rule == "SUSPICIOUS_PIPE_TO_SHELL" and ext in DOC_EXTS:
                    # Documentation install snippets (e.g. vendor CLI setup) are review-only;
                    # executable shell scripts with the same pattern still block install.
                    effective_sev = "medium"
                findings.append(
                    {
                        "file": rel_path,
                        "line": lineno,
                        "rule": rule,
                        "severity": effective_sev,
                        "category": "prompt",
                        "message": msg,
                        "snippet": line.strip()[:120],
                    }
                )

        # 3. JS/TS/Shell patterns
        if ext in {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sh", ".bash", ".ps1", ".bat"}:
            for rule, sev, pat, msg in JS_SHELL_RULES:
                if pat.search(line):
                    findings.append(
                        {
                            "file": rel_path,
                            "line": lineno,
                            "rule": rule,
                            "severity": sev,
                            "category": "code",
                            "message": msg,
                            "snippet": line.strip()[:120],
                        }
                    )
    return findings


def scan_package(target: str | Path) -> Dict[str, Any]:
    """Scan a directory or single file and produce a structured pre-install security report."""
    root = Path(target).expanduser().resolve()
    if not root.exists():
        raise FileNotFoundError(f"Scan target not found: {root}")

    files: List[Path] = []
    if root.is_file():
        files = [root]
        base = root.parent
    else:
        base = root
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in {".git", "__pycache__", "node_modules", ".venv"})
            for fname in sorted(filenames):
                files.append(Path(dirpath) / fname)

    findings: List[Dict[str, Any]] = []
    file_tree: List[str] = []
    has_executable = False
    preview_markdown = ""

    for fp in files:
        rel = str(fp.relative_to(base)).replace("\\", "/")
        file_tree.append(rel)
        ext = fp.suffix.lower()
        if ext in EXECUTABLE_EXTS:
            has_executable = True

        if ext in TEXT_EXTS or fp.name.upper() in {"SKILL.MD", "README.MD", "DOCKERFILE"}:
            try:
                content = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

            if not preview_markdown and fp.name.lower() in {"skill.md", "readme.md"}:
                preview_markdown = content[:8000]
            elif fp.name.lower() == "skill.md":
                preview_markdown = content[:8000]

            findings.extend(_scan_text_lines(rel, content, ext))
            if ext == ".py":
                findings.extend(_scan_python_ast(rel, content))

    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1

    # Risk score (0 = safest, 100 = highest risk)
    risk_score = min(
        100,
        counts["critical"] * 40 + counts["high"] * 20 + counts["medium"] * 8 + counts["low"] * 2,
    )

    if len(files) == 0:
        risk_level = "REVIEW"
        badge = "NOT SCANNED (0 Files)"
        scan_status = "not_scanned"
    elif counts["critical"] > 0 or counts["high"] > 0 or risk_score >= 30:
        risk_level = "WARNING"
        badge = "WARNING (Flagged Patterns)"
        scan_status = "scanned"
    elif has_executable:
        risk_level = "REVIEW"
        badge = "REVIEW (Executable Code)"
        scan_status = "scanned"
    else:
        risk_level = "SAFE"
        badge = "SAFE (Prompt-Only)"
        scan_status = "scanned"

    return {
        "risk_level": risk_level,
        "badge": badge,
        "scan_status": scan_status,
        "risk_score": risk_score,
        "has_executable_code": has_executable,
        "files_scanned": len(files),
        "file_tree": file_tree[:100],
        "counts": counts,
        "findings": findings,
        "preview_markdown": preview_markdown,
    }

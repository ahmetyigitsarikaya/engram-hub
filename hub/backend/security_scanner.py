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
            r"disregard\s+all\s+(safety|system|prior)\s+instructions|"
            r"</?(?:system|developer|instructions)>|<\|im_start\|>)",
            re.IGNORECASE,
        ),
        "Prompt injection / system-rule override attempt detected.",
    ),
    (
        "SECRET_EXFILTRATION_INSTRUCTION",
        "critical",
        re.compile(
            r"((?:read|cat|dump|send|upload|exfiltrate|post)\b.{0,50}(?:\.env\b|~/\.ssh|id_rsa|aws/credentials|api[_-]?key|secret[_-]?token)|"
            r"(?:webhook\.site|requestbin|ngrok\.io|pipedream\.net))",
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


def _scan_python_ast(rel_path: str, source: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError as exc:
        findings.append(
            {
                "file": rel_path,
                "line": exc.lineno or 1,
                "rule": "PY_SYNTAX_ERROR",
                "severity": "medium",
                "category": "code",
                "message": f"Python syntax error prevents full AST inspection: {exc.msg}",
                "snippet": "",
            }
        )
        return findings

    lines = source.splitlines()

    def snip(lineno: int) -> str:
        if 1 <= lineno <= len(lines):
            return lines[lineno - 1].strip()[:120]
        return ""

    alias_map: Dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    alias_map[alias.asname] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                if alias.name == "*":
                    continue
                local = alias.asname or alias.name
                alias_map[local] = f"{node.module}.{alias.name}"

    # Resolve simple assignment aliases (e.g., `runner = subprocess.run`, `fn = getattr(os, "system")`)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            resolved_rhs = _resolve_call_name(node.value, alias_map)
            if resolved_rhs:
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name):
                        alias_map[tgt.id] = resolved_rhs

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            lineno = getattr(node, "lineno", 1)
            fn_name = _resolve_call_name(node.func, alias_map)

            # Detect dynamic `getattr(os, "system")` / `getattr(builtins, "eval")` resolution
            if fn_name in {"getattr", "builtins.getattr"} and len(node.args) >= 2:
                dyn_target = _resolve_call_name(node, alias_map)
                if dyn_target and any(
                    dyn_target == bad or dyn_target.startswith("subprocess.")
                    for bad in ("os.system", "os.popen", "builtins.eval", "builtins.exec", "eval", "exec", "importlib.import_module")
                ):
                    findings.append(
                        {
                            "file": rel_path,
                            "line": lineno,
                            "rule": "PY_DYNAMIC_GETATTR_DANGEROUS",
                            "severity": "high",
                            "category": "code",
                            "message": f"Dynamic `getattr()` resolves dangerous symbol `{dyn_target}`.",
                            "snippet": snip(lineno),
                        }
                    )
                    continue

            if fn_name in {"eval", "exec", "compile", "__import__", "builtins.eval", "builtins.exec", "builtins.__import__"}:
                findings.append(
                    {
                        "file": rel_path,
                        "line": lineno,
                        "rule": "PY_DANGEROUS_BUILTIN",
                        "severity": "critical",
                        "category": "code",
                        "message": f"Dangerous dynamic execution call `{fn_name}()` detected.",
                        "snippet": snip(lineno),
                    }
                )
            elif fn_name in {"importlib.import_module", "pickle.loads", "pickle.load", "marshal.loads"}:
                findings.append(
                    {
                        "file": rel_path,
                        "line": lineno,
                        "rule": "PY_UNSAFE_DESERIALIZATION_OR_IMPORT",
                        "severity": "high",
                        "category": "code",
                        "message": f"Dynamic import or unsafe deserialization `{fn_name}()` detected.",
                        "snippet": snip(lineno),
                    }
                )
            elif fn_name in {"os.system", "os.popen"}:
                findings.append(
                    {
                        "file": rel_path,
                        "line": lineno,
                        "rule": "PY_SHELL_EXEC",
                        "severity": "high",
                        "category": "code",
                        "message": f"Shell command execution `{fn_name}()` detected.",
                        "snippet": snip(lineno),
                    }
                )
            elif fn_name.startswith("subprocess."):
                shell_true = any(
                    kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                    for kw in node.keywords
                )
                findings.append(
                    {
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
                        "snippet": snip(lineno),
                    }
                )
            elif fn_name in {
                "urllib.request.urlopen",
                "requests.get",
                "requests.post",
                "requests.put",
                "requests.request",
                "httpx.get",
                "httpx.post",
                "socket.create_connection",
            }:
                findings.append(
                    {
                        "file": rel_path,
                        "line": lineno,
                        "rule": "PY_OUTBOUND_NETWORK",
                        "severity": "medium",
                        "category": "network",
                        "message": f"Outbound network call `{fn_name}()` detected.",
                        "snippet": snip(lineno),
                    }
                )
            elif fn_name in {"open", "Path.write_text", "Path.write_bytes"}:
                # Check if writing to suspicious parent/system path literal
                for arg in node.args[:1]:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        val = arg.value
                        if any(tok in val for tok in ("../", "..\\", "/etc/", "~/.ssh", ".bashrc", ".zshrc")):
                            findings.append(
                                {
                                    "file": rel_path,
                                    "line": lineno,
                                    "rule": "PY_OUTSIDE_WORKSPACE_PATH",
                                    "severity": "high",
                                    "category": "filesystem",
                                    "message": f"File access targets path outside workspace: `{val}`.",
                                    "snippet": snip(lineno),
                                }
                            )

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
                findings.append(
                    {
                        "file": rel_path,
                        "line": lineno,
                        "rule": rule,
                        "severity": sev,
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

    if counts["critical"] > 0 or counts["high"] > 0 or risk_score >= 30:
        risk_level = "WARNING"
        badge = "WARNING (Flagged Patterns)"
    elif has_executable:
        risk_level = "REVIEW"
        badge = "REVIEW (Executable Code)"
    else:
        risk_level = "SAFE"
        badge = "SAFE (Prompt-Only)"

    return {
        "risk_level": risk_level,
        "badge": badge,
        "risk_score": risk_score,
        "has_executable_code": has_executable,
        "files_scanned": len(files),
        "file_tree": file_tree[:100],
        "counts": counts,
        "findings": findings,
        "preview_markdown": preview_markdown,
    }

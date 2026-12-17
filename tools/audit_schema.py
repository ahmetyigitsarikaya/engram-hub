#!/usr/bin/env python3
"""
Unified Audit Output Schema, Scoring, Formatters (JSON / Markdown / SARIF 2.1.0),
and Common File-Walking Utilities for all engram-hub v2.0.0 auditors.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

_VERSION_FILE = Path(__file__).resolve().parent.parent / "VERSION"
SCHEMA_VERSION = _VERSION_FILE.read_text(encoding="utf-8").strip() if _VERSION_FILE.exists() else "2.2.1"
_INLINE_IGNORE_RE = re.compile(r"engram-ignore(?:\s*:\s*([A-Za-z0-9_,\-\s]+))?", re.IGNORECASE)

SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")
SEVERITY_WEIGHTS = {"critical": 25, "high": 12, "medium": 4, "low": 1, "info": 0}
SEVERITY_PENALTY_CAPS = {"critical": 100, "high": 100, "medium": 28, "low": 12, "info": 0}
SARIF_LEVEL_MAP = {
    "critical": "error",
    "high": "error",
    "medium": "warning",
    "low": "note",
    "info": "note",
}

DEFAULT_IGNORE_DIRS: Set[str] = {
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
    "vendor",
    "bin",
    "obj",
    ".idea",
    ".vscode",
    ".claude",
    ".cursor",
    ".windsurf",
    "third_party",
}


def make_finding(
    *,
    fid: str,
    severity: str,
    category: str,
    file: str,
    line: int,
    rule: str,
    message: str,
    suggestion: str = "",
    snippet: str = "",
) -> Dict[str, Any]:
    sev = severity.lower()
    if sev not in SEVERITY_WEIGHTS:
        sev = "info"
    return {
        "id": fid,
        "severity": sev,
        "category": category,
        "file": file.replace("\\", "/"),
        "line": max(1, int(line)),
        "rule": rule,
        "message": message,
        "suggestion": suggestion,
        "snippet": snippet[:160],
    }


def load_project_config(target: str | Path) -> Dict[str, Any]:
    """Load optional `.engram.json` from target directory (or parent if file)."""
    p = Path(target).expanduser().resolve()
    root = p if p.is_dir() else p.parent
    cfg_path = root / ".engram.json"
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _is_inline_ignored(
    root: Path,
    rel_file: str,
    line_no: int,
    rule: str,
    cache: Dict[str, List[str]],
) -> bool:
    if not rel_file:
        return False
    fp = root / rel_file if root.is_dir() else root
    key = str(fp)
    if key not in cache:
        try:
            cache[key] = fp.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            cache[key] = []
    lines = cache[key]
    if not lines:
        return False
    rule_up = rule.upper()
    for idx in (line_no - 1, line_no - 2):
        if 0 <= idx < len(lines):
            m = _INLINE_IGNORE_RE.search(lines[idx])
            if m:
                spec = (m.group(1) or "").strip()
                if not spec:
                    return True
                allowed = {tok.strip().upper() for tok in spec.split(",") if tok.strip()}
                if rule_up in allowed or "*" in allowed:
                    return True
    return False


def apply_suppressions(
    findings: List[Dict[str, Any]],
    target: str | Path,
) -> Tuple[List[Dict[str, Any]], int]:
    """Filter findings using `.engram.json` rules/paths and inline `engram-ignore` comments."""
    if not findings:
        return [], 0
    root = Path(target).expanduser().resolve()
    cfg = load_project_config(root)
    disabled_rules = {str(r).strip().upper() for r in cfg.get("disabled_rules", []) if str(r).strip()}
    ignore_paths = [str(g).strip().replace("\\", "/") for g in cfg.get("ignore_paths", []) if str(g).strip()]
    min_sev = str(cfg.get("min_severity") or "").strip().lower()
    min_idx = SEVERITY_ORDER.index(min_sev) if min_sev in SEVERITY_ORDER else len(SEVERITY_ORDER) - 1

    kept: List[Dict[str, Any]] = []
    suppressed = 0
    line_cache: Dict[str, List[str]] = {}

    for f in findings:
        rule = str(f.get("rule") or "")
        rel = str(f.get("file") or "").replace("\\", "/")
        sev = str(f.get("severity") or "info").lower()
        sev_idx = SEVERITY_ORDER.index(sev) if sev in SEVERITY_ORDER else len(SEVERITY_ORDER) - 1

        if rule.upper() in disabled_rules or sev_idx > min_idx:
            suppressed += 1
            continue
        if any(fnmatch.fnmatch(rel, pat) or rel.startswith(pat.rstrip("/") + "/") for pat in ignore_paths):
            suppressed += 1
            continue
        if _is_inline_ignored(root, rel, int(f.get("line") or 1), rule, line_cache):
            suppressed += 1
            continue
        kept.append(f)

    return kept, suppressed


def build_report(
    *,
    tool: str,
    target: str | Path,
    findings: List[Dict[str, Any]],
    external_tools_used: Optional[List[str]] = None,
    extra: Optional[Dict[str, Any]] = None,
    respect_suppressions: bool = True,
) -> Dict[str, Any]:
    suppressed = 0
    if respect_suppressions:
        findings, suppressed = apply_suppressions(findings, target)

    summary = {s: 0 for s in SEVERITY_ORDER}
    for f in findings:
        sev = f.get("severity", "info")
        if sev in summary:
            summary[sev] += 1

    penalty = sum(
        min(summary[s] * SEVERITY_WEIGHTS[s], SEVERITY_PENALTY_CAPS[s])
        for s in SEVERITY_ORDER
    )
    score = max(0, 100 - penalty)

    report: Dict[str, Any] = {
        "tool": tool,
        "version": SCHEMA_VERSION,
        "target": str(Path(target).expanduser().resolve()),
        "score": score,
        "summary": summary,
        "suppressed": suppressed,
        "external_tools_used": list(external_tools_used or []),
        "findings": findings,
    }
    if extra:
        report.update(extra)
    return report


def should_fail(report: Dict[str, Any], fail_on: Optional[str]) -> bool:
    if not fail_on:
        return False
    threshold = fail_on.lower()
    if threshold not in ("critical", "high", "medium", "low"):
        return False
    idx = SEVERITY_ORDER.index(threshold)
    summary = report.get("summary") or {}
    return any(int(summary.get(sev, 0)) > 0 for sev in SEVERITY_ORDER[: idx + 1])


def format_markdown(report: Dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        f"# {report['tool']} Report (v{report['version']})",
        f"- **Target**: `{report['target']}`",
        f"- **Score**: **{report['score']}/100**",
        f"- **Summary**: critical={s['critical']}, high={s['high']}, medium={s['medium']}, low={s['low']}, info={s['info']}",
    ]
    if report.get("external_tools_used"):
        lines.append(f"- **External Tools**: {', '.join(report['external_tools_used'])}")
    lines.append("")
    if not report["findings"]:
        lines.append("No findings reported.")
        return "\n".join(lines)

    lines.append("| Severity | Rule | File:Line | Message |")
    lines.append("| :--- | :--- | :--- | :--- |")
    for f in report["findings"][:200]:
        msg = str(f["message"]).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| `{f['severity'].upper()}` | `{f['rule']}` | `{f['file']}:{f['line']}` | {msg} |")
    if len(report["findings"]) > 200:
        lines.append(f"\n... ({len(report['findings']) - 200} more findings omitted in Markdown preview)")
    return "\n".join(lines)


def format_sarif(report: Dict[str, Any]) -> Dict[str, Any]:
    rules_map: Dict[str, Dict[str, Any]] = {}
    results: List[Dict[str, Any]] = []

    for f in report["findings"]:
        rid = f["rule"]
        if rid not in rules_map:
            rules_map[rid] = {
                "id": rid,
                "name": rid,
                "shortDescription": {"text": f["message"][:200]},
                "help": {"text": f.get("suggestion") or f["message"]},
            }
        results.append(
            {
                "ruleId": rid,
                "level": SARIF_LEVEL_MAP.get(f["severity"], "note"),
                "message": {"text": f["message"]},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": f["file"]},
                            "region": {"startLine": f["line"]},
                        }
                    }
                ],
            }
        )

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": f"engram-hub/{report['tool']}",
                        "version": report["version"],
                        "rules": list(rules_map.values()),
                    }
                },
                "results": results,
            }
        ],
    }


def emit_report(report: Dict[str, Any], fmt: str = "json") -> str:
    fmt = fmt.lower()
    if fmt == "markdown":
        return format_markdown(report)
    if fmt == "sarif":
        return json.dumps(format_sarif(report), indent=2, ensure_ascii=False)
    return json.dumps(report, indent=2, ensure_ascii=False)


def iter_target_files(
    target: str | Path,
    *,
    extensions: Optional[Set[str]] = None,
    filenames: Optional[Set[str]] = None,
    ignore_dirs: Optional[Set[str]] = None,
    max_file_bytes: int = 2 * 1024 * 1024,
) -> Iterable[tuple[Path, str]]:
    """Yield (absolute_path, relative_posix_path) for matching files under target."""
    root = Path(target).expanduser().resolve()
    if not root.exists():
        raise FileNotFoundError(f"Target not found: {root}")
    if root.is_file():
        yield root, root.name
        return

    skip = DEFAULT_IGNORE_DIRS | (ignore_dirs or set())
    for dirpath, dirnames, fnames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip)
        for fn in sorted(fnames):
            fp = Path(dirpath) / fn
            ext = fp.suffix.lower()
            if extensions is not None or filenames is not None:
                ext_ok = extensions is not None and ext in extensions
                name_ok = filenames is not None and (fn in filenames or fn.lower() in filenames)
                if not (ext_ok or name_ok):
                    continue
            try:
                if fp.stat().st_size > max_file_bytes:
                    continue
            except OSError:
                continue
            rel = str(fp.relative_to(root)).replace("\\", "/")
            yield fp, rel


def add_common_cli_args(parser) -> None:
    parser.add_argument("target", nargs="?", default=".", help="File or directory to audit")
    parser.add_argument("--format", choices=("json", "markdown", "sarif"), default="json")
    parser.add_argument("--fail-on", choices=("critical", "high", "medium", "low"), default=None)

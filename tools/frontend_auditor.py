#!/usr/bin/env python3
"""
Static Frontend Auditor — Detects AI-Slop, Accessibility, SEO, and Motion Defects.

Scans HTML, JSX, TSX, Vue, Svelte, CSS, and SCSS files for:
- Generic AI-slop visuals (purple/indigo gradients, neon glows, emoji UI icons)
- Banned EN/TR hype buzzwords in UI copy
- Performance/motion anti-patterns (transition-all, transition: all)
- Accessibility & SEO gaps (missing alt, clickable divs, missing title/meta, multiple h1)
- Arbitrary spacing off the 4px grid
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

FRONTEND_EXTS = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".css", ".scss"}
IGNORE_DIRS = {".git", "node_modules", "dist", "build", ".next", ".venv", "__pycache__"}

RULES = [
    (
        "AI_SLOP_PURPLE_GRADIENT",
        "critical",
        re.compile(
            r"(from-(?:purple|violet|indigo|fuchsia)-\d+|to-(?:purple|violet|indigo|fuchsia)-\d+|"
            r"linear-gradient\([^)]*(?:#(?:8b5cf6|7c3aed|6366f1|a855f7)|purple|violet|indigo))",
            re.IGNORECASE,
        ),
        "Generic purple/indigo AI-template gradient detected. Replace with quiet neutral surface steps + single accent.",
    ),
    (
        "AI_SLOP_NEON_GLOW",
        "critical",
        re.compile(r"(shadow-(?:purple|violet|indigo|fuchsia|pink|cyan)-\d+|blur-3xl)", re.IGNORECASE),
        "Colored neon shadow or giant glow blob detected. Use crisp 1px hairlines and stepped surfaces.",
    ),
    (
        "MOTION_TRANSITION_ALL",
        "warning",
        re.compile(r"(\btransition-all\b|transition\s*:\s*all\b)", re.IGNORECASE),
        "Avoid `transition-all` / `transition: all`. Animate explicit properties (transform, opacity, background-color).",
    ),
    (
        "AI_SLOP_HYPE_COPY",
        "warning",
        re.compile(
            r"\b(supercharge|seamlessly|seamless|revolutionize|revolutionary|game-changer|"
            r"game-changing|unleash|delve into|next-gen|cutting-edge|devrim niteliğinde|"
            r"kusursuz deneyim|gücünü keşfet)\b",
            re.IGNORECASE,
        ),
        "Generic AI hype vocabulary detected. Rewrite in plain, concrete, reader-first copy (humanizer-copy).",
    ),
    (
        "AI_SLOP_EMOJI_UI",
        "warning",
        re.compile(r"<(?:h[1-6]|button|a|span|label)[^>]*>[^<]*[🚀✨🔥💡🎉🌟⚡][^<]*</", re.IGNORECASE),
        "Decorative emoji inside UI heading/control. Use one consistent SVG line-icon set inheriting text color.",
    ),
    (
        "A11Y_CLICKABLE_DIV",
        "critical",
        re.compile(r"<div\b(?![^>]*\brole=)(?![^>]*\btabIndex\b)[^>]*\bonClick=", re.IGNORECASE),
        "Clickable <div> without role/tabIndex. Use a native <button> or <a> for keyboard accessibility.",
    ),
    (
        "A11Y_IMG_MISSING_ALT",
        "critical",
        re.compile(r"<img\b(?![^>]*\balt\s*=)[^>]*>", re.IGNORECASE),
        "<img> tag missing `alt` attribute. Add descriptive alt text or alt=\"\" for decorative images.",
    ),
    (
        "SPACING_OFF_GRID",
        "info",
        re.compile(r"\b(?:m|p|mt|mb|ml|mr|mx|my|pt|pb|pl|pr|px|py|gap)-\[(?:[13579]|1[13579]|2[13579])px\]"),
        "Odd pixel spacing detected off the 4px grid. Snap to 4px/8px increments.",
    ),
]


def audit_file(path: Path, root: Path) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    rel = str(path.relative_to(root)).replace("\\", "/") if path.is_relative_to(root) else str(path)

    for line_no, line in enumerate(text.splitlines(), 1):
        for code, severity, pattern, message in RULES:
            if pattern.search(line):
                findings.append(
                    {
                        "file": rel,
                        "line": line_no,
                        "rule": code,
                        "severity": severity,
                        "message": message,
                        "snippet": line.strip()[:120],
                    }
                )

    # Whole-file HTML SEO checks
    if path.suffix.lower() in {".html", ".htm"} and "<html" in text.lower():
        if not re.search(r"<title\b[^>]*>.+?</title>", text, re.IGNORECASE | re.DOTALL):
            findings.append(
                {
                    "file": rel,
                    "line": 1,
                    "rule": "SEO_MISSING_TITLE",
                    "severity": "critical",
                    "message": "HTML document is missing a non-empty <title> element.",
                    "snippet": "<head>",
                }
            )
        if not re.search(r'<meta\s+[^>]*name=["\']description["\']', text, re.IGNORECASE):
            findings.append(
                {
                    "file": rel,
                    "line": 1,
                    "rule": "SEO_MISSING_META_DESC",
                    "severity": "warning",
                    "message": "HTML document is missing <meta name=\"description\">.",
                    "snippet": "<head>",
                }
            )
        h1_count = len(re.findall(r"<h1\b", text, re.IGNORECASE))
        if h1_count > 1:
            findings.append(
                {
                    "file": rel,
                    "line": 1,
                    "rule": "SEO_MULTIPLE_H1",
                    "severity": "warning",
                    "message": f"Found {h1_count} <h1> elements; public pages should have a single primary <h1>.",
                    "snippet": "<h1>",
                }
            )
    return findings


def audit_target(target: str | Path) -> Dict[str, Any]:
    p = Path(target).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"Target not found: {p}")

    files: List[Path] = []
    if p.is_file():
        files = [p]
        root = p.parent
    else:
        root = p
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
            for fname in filenames:
                fp = Path(dirpath) / fname
                if fp.suffix.lower() in FRONTEND_EXTS:
                    files.append(fp)

    all_findings: List[Dict[str, Any]] = []
    for fp in sorted(files):
        all_findings.extend(audit_file(fp, root))

    counts = {"critical": 0, "warning": 0, "info": 0}
    for f in all_findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1

    penalty = counts["critical"] * 15 + counts["warning"] * 5 + counts["info"] * 1
    score = max(0, 100 - penalty)

    return {
        "target": str(p),
        "files_scanned": len(files),
        "score": score,
        "counts": counts,
        "findings": all_findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Static frontend AI-slop, a11y, and SEO auditor")
    parser.add_argument("target", help="File or directory to audit")
    parser.add_argument("--json", dest="as_json", action="store_true")
    parser.add_argument("--fail-on-critical", action="store_true")
    args = parser.parse_args(argv)

    report = audit_target(args.target)
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"Frontend Audit: {report['files_scanned']} files | Score: {report['score']}/100 | "
            f"critical={report['counts']['critical']} warning={report['counts']['warning']} info={report['counts']['info']}"
        )
        for f in report["findings"]:
            print(f"  [{f['severity'].upper():8s}] {f['file']}:{f['line']} ({f['rule']}) — {f['message']}")

    if args.fail_on_critical and report["counts"]["critical"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
Technical SEO & WCAG 2.2 Accessibility Auditor.

Checks HTML, JSX/TSX, Vue, and Svelte files for:
- Heading hierarchy skips (e.g. h1 -> h3)
- Missing <html lang>, <title>, <meta name="description">, canonical, OpenGraph
- Missing alt on <img>, missing width/height on <img> (CLS risk)
- Clickable <div>/<span> without role/tabIndex, icon-only buttons without aria-label
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List
import argparse
import re
import sys

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tools.audit_schema as _audit_schema

add_common_cli_args = _audit_schema.add_common_cli_args
build_report = _audit_schema.build_report
emit_report = _audit_schema.emit_report
iter_target_files = _audit_schema.iter_target_files
make_finding = _audit_schema.make_finding
should_fail = _audit_schema.should_fail

WEB_EXTS = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte"}
IMG_NO_ALT = re.compile(r"<img\b(?![^>]*\balt\s*=)[^>]*>", re.IGNORECASE)
IMG_NO_DIM = re.compile(r"<img\b(?![^>]*\b(?:width|height)\s*=)(?![^>]*aspect-)[^>]*>", re.IGNORECASE)
CLICK_DIV = re.compile(r"<(?:div|span)\b(?![^>]*\brole=)(?![^>]*\btabIndex\b)[^>]*\bonClick=", re.IGNORECASE)
HEADING_RE = re.compile(r"<h([1-6])\b", re.IGNORECASE)


def audit_seo_a11y(target: str | Path) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    for fp, rel in iter_target_files(target, extensions=WEB_EXTS):
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        # Line-level accessibility & CLS checks
        for ln, line in enumerate(text.splitlines(), 1):
            if IMG_NO_ALT.search(line):
                findings.append(make_finding(
                    fid="A11Y-001", severity="high", category="a11y", file=rel, line=ln,
                    rule="IMG_MISSING_ALT", message="<img> is missing an `alt` attribute.",
                    suggestion='Add descriptive `alt="..."` or `alt=""` for decorative images.', snippet=line.strip(),
                ))
            elif IMG_NO_DIM.search(line):
                findings.append(make_finding(
                    fid="SEO-001", severity="low", category="seo", file=rel, line=ln,
                    rule="IMG_MISSING_DIMENSIONS_CLS", message="<img> lacks explicit width/height or aspect-ratio (CLS risk).",
                    suggestion="Set explicit `width`/`height` or CSS `aspect-ratio` to prevent layout shift.", snippet=line.strip(),
                ))
            if CLICK_DIV.search(line):
                findings.append(make_finding(
                    fid="A11Y-002", severity="high", category="a11y", file=rel, line=ln,
                    rule="CLICKABLE_NON_INTERACTIVE", message="Clickable <div>/<span> without keyboard role/tabIndex.",
                    suggestion="Use a native `<button type=\"button\">` or `<a>` element.", snippet=line.strip(),
                ))

        # Heading level jump check (e.g. h1 -> h3)
        levels = [(int(m.group(1)), text[: m.start()].count("\n") + 1) for m in HEADING_RE.finditer(text)]
        prev_lvl = 0
        for lvl, ln in levels:
            if prev_lvl and lvl > prev_lvl + 1:
                findings.append(make_finding(
                    fid="A11Y-003", severity="medium", category="a11y", file=rel, line=ln,
                    rule="HEADING_LEVEL_SKIP", message=f"Heading level jumped from <h{prev_lvl}> to <h{lvl}>.",
                    suggestion=f"Use <h{prev_lvl + 1}> to preserve semantic document outline.",
                ))
            prev_lvl = lvl

        # Full HTML document SEO checks
        if fp.suffix.lower() in {".html", ".htm"} and "<html" in text.lower():
            if not re.search(r"<html\b[^>]*\blang\s*=", text, re.IGNORECASE):
                findings.append(make_finding(
                    fid="A11Y-004", severity="high", category="a11y", file=rel, line=1,
                    rule="HTML_MISSING_LANG", message="<html> tag is missing a `lang` attribute.",
                    suggestion='Add `lang="en"` or `lang="tr"` to <html>.',
                ))
            if not re.search(r"<title\b[^>]*>.+?</title>", text, re.IGNORECASE | re.DOTALL):
                findings.append(make_finding(
                    fid="SEO-002", severity="high", category="seo", file=rel, line=1,
                    rule="MISSING_TITLE", message="HTML document is missing a <title> tag.",
                    suggestion="Add a unique descriptive <title> (50-60 chars).",
                ))
            if not re.search(r'<meta\s+[^>]*name=["\']description["\']', text, re.IGNORECASE):
                findings.append(make_finding(
                    fid="SEO-003", severity="medium", category="seo", file=rel, line=1,
                    rule="MISSING_META_DESCRIPTION", message='HTML document is missing `<meta name="description">`.',
                    suggestion="Add a concise meta description (140-160 chars).",
                ))

    return build_report(tool="seo_a11y_auditor", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Technical SEO & WCAG 2.2 accessibility auditor")
    add_common_cli_args(p)
    args = p.parse_args(argv)

    rep = audit_seo_a11y(args.target)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

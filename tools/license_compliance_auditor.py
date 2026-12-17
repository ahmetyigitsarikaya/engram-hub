#!/usr/bin/env python3
"""
License Compliance Auditor.

Checks root LICENSE presence and scans declared licenses in LICENSE,
package.json, Cargo.toml, composer.json, and pyproject.toml against an
allowed permissive license policy (MIT, Apache-2.0, BSD, ISC, Unlicense, CC0, CC-BY-4.0).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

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

DISALLOWED_PATTERNS = [
    ("AGPL", re.compile(r"\bAGPL\b|Affero General Public License", re.IGNORECASE)),
    ("GPL", re.compile(r"\bGPL(?:v[23]|-[23]\.0)?\b|GNU General Public License", re.IGNORECASE)),
    ("LGPL", re.compile(r"\bLGPL\b|Lesser General Public License", re.IGNORECASE)),
    ("SSPL", re.compile(r"\bSSPL\b|Server Side Public License", re.IGNORECASE)),
    ("CC-BY-NC", re.compile(r"CC-BY-NC|NonCommercial", re.IGNORECASE)),
    ("CC-BY-ND", re.compile(r"CC-BY-ND|NoDerivatives", re.IGNORECASE)),
]


def _check_license_string(rel: str, lic_str: str, findings: List[Dict[str, Any]]) -> None:
    for label, pat in DISALLOWED_PATTERNS:
        if pat.search(lic_str):
            findings.append(make_finding(
                fid="LIC-002", severity="high", category="license", file=rel, line=1,
                rule="DISALLOWED_LICENSE_DETECTED",
                message=f"Disallowed or copyleft/restricted license `{label}` detected in `{rel}`.",
                suggestion="Verify legal compatibility or replace with a permissive (MIT/Apache-2.0/BSD/ISC) alternative.",
                snippet=lic_str[:120],
            ))
            return


def audit_licenses(target: str | Path) -> Dict[str, Any]:
    root = Path(target).expanduser().resolve()
    findings: List[Dict[str, Any]] = []

    if root.is_dir():
        lic_files = [
            p for p in root.iterdir()
            if p.is_file() and re.match(r"^(license|licence|copying)(\.[a-z0-9]+)?$", p.name, re.IGNORECASE)
        ]
        if not lic_files:
            findings.append(make_finding(
                fid="LIC-001", severity="medium", category="license", file=".", line=1,
                rule="MISSING_ROOT_LICENSE",
                message="Repository root has no LICENSE file (defaults to All Rights Reserved).",
                suggestion="Add an explicit LICENSE file (e.g. MIT or Apache-2.0).",
            ))
        else:
            txt = lic_files[0].read_text(encoding="utf-8", errors="replace")[:4000]
            _check_license_string(lic_files[0].name, txt, findings)

    for fp, rel in iter_target_files(root, filenames={"package.json", "composer.json", "cargo.toml", "pyproject.toml"}):
        lname = fp.name.lower()
        try:
            text = fp.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        if lname in {"package.json", "composer.json"}:
            try:
                data = json.loads(text)
                lic = data.get("license")
                if isinstance(lic, str) and lic.strip():
                    _check_license_string(rel, lic, findings)
            except Exception:
                pass
        else:
            m = re.search(r"""^\s*license\s*=\s*['"]([^'"]+)['"]""", text, re.MULTILINE)
            if m:
                _check_license_string(rel, m.group(1), findings)

    return build_report(tool="license_compliance_auditor", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Project and manifest license compliance auditor")
    add_common_cli_args(p)
    args = p.parse_args(argv)

    rep = audit_licenses(args.target)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

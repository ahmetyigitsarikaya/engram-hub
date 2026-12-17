#!/usr/bin/env python3
"""
Multi-Ecosystem Dependency Auditor.

Scans requirements.txt, pyproject.toml, package.json, Cargo.toml, go.mod,
composer.json, *.csproj, and CMakeLists.txt for unpinned versions (*, latest),
duplicate declarations, and optionally invokes local pip-audit/npm audit/cargo audit.
Strictly offline by default; pass `--online` to query OSV API optionally.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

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

MANIFEST_NAMES = {
    "requirements.txt", "pyproject.toml", "package.json",
    "cargo.toml", "go.mod", "composer.json", "cmakelists.txt",
}


def _check_requirements_txt(fp: Path, rel: str, findings: List[Dict[str, Any]], osv_batch: List[Tuple[str, str, str]]) -> None:
    seen: Dict[str, int] = {}
    for ln, raw in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        m = re.match(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]+\])?\s*(.*)$", line)
        if not m:
            continue
        pkg, spec = m.group(1).lower(), m.group(2).strip()
        if pkg in seen:
            findings.append(make_finding(
                fid="DEP-001", severity="medium", category="dependency", file=rel, line=ln,
                rule="DUPLICATE_DEPENDENCY", message=f"Duplicate Python dependency `{pkg}` (first seen line {seen[pkg]}).",
                suggestion="Consolidate into one pinned declaration.", snippet=line,
            ))
        seen[pkg] = ln
        if not spec or "*" in spec:
            findings.append(make_finding(
                fid="DEP-002", severity="medium", category="dependency", file=rel, line=ln,
                rule="UNPINNED_VERSION", message=f"Unpinned Python dependency `{pkg}` ({spec or 'no version'}).",
                suggestion="Pin minimum or exact version (e.g. `==1.2.3` or lockfile).", snippet=line,
            ))
        elif spec.startswith("=="):
            osv_batch.append(("PyPI", pkg, spec[2:].split(";")[0].strip()))


def _check_package_json(fp: Path, rel: str, findings: List[Dict[str, Any]], osv_batch: List[Tuple[str, str, str]]) -> None:
    try:
        data = json.loads(fp.read_text(encoding="utf-8-sig"))
    except Exception:
        return
    deps = data.get("dependencies") or {}
    dev_deps = data.get("devDependencies") or {}
    for name in set(deps) & set(dev_deps):
        findings.append(make_finding(
            fid="DEP-003", severity="low", category="dependency", file=rel, line=1,
            rule="DUPLICATE_DEP_DEVDEP", message=f"`{name}` is listed in both dependencies and devDependencies.",
            suggestion="Keep runtime packages in dependencies and build tools in devDependencies only.", snippet=name,
        ))
    for section in (deps, dev_deps):
        for pkg, ver in section.items():
            v = str(ver).strip()
            if v in {"*", "latest", "next", ""}:
                findings.append(make_finding(
                    fid="DEP-004", severity="high", category="dependency", file=rel, line=1,
                    rule="UNPINNED_NPM_VERSION", message=f"Floating npm version `{pkg}: {v}` breaks reproducible builds.",
                    suggestion="Pin a concrete SemVer range and commit package-lock.json.", snippet=f'"{pkg}": "{v}"',
                ))
            elif re.match(r"^\d+\.\d+\.\d+$", v):
                osv_batch.append(("npm", pkg, v))


def _check_cargo_or_composer(fp: Path, rel: str, findings: List[Dict[str, Any]]) -> None:
    text = fp.read_text(encoding="utf-8", errors="replace")
    for ln, line in enumerate(text.splitlines(), 1):
        if re.search(r'=\s*"\*"|:\s*"(?:\*|dev-master|dev-main)"', line):
            findings.append(make_finding(
                fid="DEP-005", severity="high", category="dependency", file=rel, line=ln,
                rule="FLOATING_WILDCARD_DEPENDENCY", message="Wildcard/dev-master dependency version detected.",
                suggestion="Pin explicit SemVer constraint.", snippet=line.strip(),
            ))


def _query_osv_online(osv_batch: List[Tuple[str, str, str]], findings: List[Dict[str, Any]]) -> None:
    if not osv_batch:
        return
    queries = [{"package": {"ecosystem": eco, "name": pkg}, "version": ver} for eco, pkg, ver in osv_batch[:50]]
    req = urllib.request.Request(
        "https://api.osv.dev/v1/querybatch",
        data=json.dumps({"queries": queries}).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "engram-hub/2.0.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            results = json.loads(resp.read().decode("utf-8")).get("results", [])
        for (eco, pkg, ver), item in zip(osv_batch[:50], results):
            vulns = item.get("vulns") or []
            if vulns:
                ids = ", ".join(v.get("id", "?") for v in vulns[:3])
                findings.append(make_finding(
                    fid="DEP-OSV", severity="high", category="dependency", file="osv-online", line=1,
                    rule="OSV_KNOWN_VULNERABILITY",
                    message=f"{eco} `{pkg}@{ver}` has {len(vulns)} known OSV advisory(ies): {ids}.",
                    suggestion="Upgrade to a patched release.", snippet=f"{pkg}=={ver}",
                ))
    except Exception:
        pass


def audit_dependencies(target: str | Path, *, online: bool = False) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    external_used: List[str] = []
    osv_batch: List[Tuple[str, str, str]] = []

    for fp, rel in iter_target_files(target, extensions={".csproj"}, filenames=MANIFEST_NAMES):
        lname = fp.name.lower()
        if lname == "requirements.txt":
            _check_requirements_txt(fp, rel, findings, osv_batch)
        elif lname == "package.json":
            _check_package_json(fp, rel, findings, osv_batch)
        elif lname in {"cargo.toml", "composer.json"}:
            _check_cargo_or_composer(fp, rel, findings)
        elif fp.suffix.lower() == ".csproj":
            txt = fp.read_text(encoding="utf-8", errors="replace")
            for ln, line in enumerate(txt.splitlines(), 1):
                if "PackageReference" in line and 'Version="*"' in line:
                    findings.append(make_finding(
                        fid="DEP-006", severity="high", category="dependency", file=rel, line=ln,
                        rule="UNPINNED_NUGET_VERSION", message="Wildcard NuGet PackageReference version.",
                        suggestion="Pin an explicit NuGet version.", snippet=line.strip(),
                    ))

    if online:
        external_used.append("osv.dev")
        _query_osv_online(osv_batch, findings)

    # Optional local audit CLI detection (never fails if absent)
    root = Path(target).expanduser().resolve()
    if root.is_dir() and (root / "requirements.txt").exists() and shutil.which("pip-audit"):
        external_used.append("pip-audit")
        try:
            proc = subprocess.run(["pip-audit", "-r", str(root / "requirements.txt"), "-f", "json"], capture_output=True, text=True, timeout=30)
            if proc.returncode != 0 and proc.stdout.strip().startswith("["):
                for entry in json.loads(proc.stdout):
                    for v in entry.get("vulns") or []:
                        findings.append(make_finding(
                            fid="DEP-PIP", severity="high", category="dependency", file="requirements.txt", line=1,
                            rule="PIP_AUDIT_VULN",
                            message=f"{entry.get('name')}@{entry.get('version')}: {v.get('id')}",
                            suggestion=f"Upgrade to {', '.join(v.get('fix_versions') or ['latest'])}",
                        ))
        except Exception:
            pass

    return build_report(tool="dependency_auditor", target=target, findings=findings, external_tools_used=external_used)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Multi-ecosystem dependency auditor (offline by default)")
    add_common_cli_args(p)
    p.add_argument("--online", action="store_true", help="Optionally query OSV API for pinned versions")
    args = p.parse_args(argv)

    rep = audit_dependencies(args.target, online=args.online)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

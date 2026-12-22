#!/usr/bin/env python3
"""
Unified Multi-Language Audit Orchestrator (`tools/audit_runner.py`).

Detects target project languages via `project_scanner.py`, executes relevant
built-in engram-hub auditors + optional installed local linters (ruff, mypy,
tsc, eslint, cargo clippy, go vet, cppcheck, dotnet, phpstan — skipped safely
when absent), merges all findings into a single scored JSON / Markdown / SARIF
2.1.0 report, and optionally records history in `brain.db` (`audit_runs`).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.api_contract_auditor import audit_api_contracts
from tools.architecture_dep_auditor import audit_architecture_deps
from tools.audit_schema import (
    add_common_cli_args,
    build_report,
    emit_report,
    make_finding,
    should_fail,
)
from tools.code_quality_auditor import audit_code_quality
from tools.dependency_auditor import audit_dependencies
from tools.docker_infra_auditor import audit_docker_infra
from tools.frontend_auditor import audit_target as audit_frontend_legacy
from tools.license_compliance_auditor import audit_licenses
from tools.project_scanner import scan_project
from tools.secret_scanner import scan_secrets
from tools.security_code_auditor import audit_security_code
from tools.seo_a11y_auditor import audit_seo_a11y
from tools.skill_token_auditor import audit_skills
from tools.sql_schema_auditor import audit_sql_schemas
from tools.systems_safety_auditor import audit_systems_safety


def _wrap_frontend_auditor(target: str | Path) -> Dict[str, Any]:
    raw = audit_frontend_legacy(target)
    sev_map = {"critical": "high", "warning": "medium", "info": "info"}
    findings = [
        make_finding(
            fid=f"FE-{i+1:03d}",
            severity=sev_map.get(f["severity"], "info"),
            category="a11y" if f["rule"].startswith("A11Y_") else ("seo" if f["rule"].startswith("SEO_") else "quality"),
            file=f["file"],
            line=f["line"],
            rule=f["rule"],
            message=f["message"],
            snippet=f.get("snippet", ""),
        )
        for i, f in enumerate(raw.get("findings", []))
    ]
    return build_report(tool="frontend_auditor", target=target, findings=findings)


BUILTIN_AUDITORS: Dict[str, Callable[[str | Path], Dict[str, Any]]] = {
    "secret_scanner": lambda t: scan_secrets(t, skip_tests=True),
    "security_code_auditor": lambda t: audit_security_code(t, skip_tests=True),
    "systems_safety_auditor": lambda t: audit_systems_safety(t, skip_tests=True),
    "dependency_auditor": audit_dependencies,
    "code_quality_auditor": audit_code_quality,
    "sql_schema_auditor": audit_sql_schemas,
    "api_contract_auditor": audit_api_contracts,
    "architecture_dep_auditor": audit_architecture_deps,
    "seo_a11y_auditor": audit_seo_a11y,
    "frontend_auditor": _wrap_frontend_auditor,
    "docker_infra_auditor": audit_docker_infra,
    "license_compliance_auditor": audit_licenses,
    "skill_token_auditor": audit_skills,
}

QUICK_SET = ["secret_scanner", "security_code_auditor", "code_quality_auditor"]


def _run_optional_external_linters(root: Path, stack: List[str]) -> tuple[List[str], List[Dict[str, Any]]]:
    used: List[str] = []
    findings: List[Dict[str, Any]] = []
    if not root.is_dir():
        return used, findings

    checks = []
    if "Python" in stack and shutil.which("ruff"):
        checks.append(("ruff", ["ruff", "check", "--output-format=concise", str(root)]))
    if "Python" in stack and shutil.which("mypy"):
        checks.append(("mypy", ["mypy", "--ignore-missing-imports", "--no-error-summary", str(root)]))
    if "Python" in stack and shutil.which("bandit"):
        checks.append(("bandit", ["bandit", "-r", "-q", "-ll", str(root)]))
    if shutil.which("semgrep"):
        checks.append(("semgrep", ["semgrep", "--config", "auto", "--quiet", "--error", str(root)]))
    if any(s in stack for s in ("TypeScript", "JavaScript", "React")) and shutil.which("npx") and (root / "tsconfig.json").exists():
        checks.append(("tsc", ["npx", "--no-install", "tsc", "--noEmit"]))
    if "Go" in stack and shutil.which("go") and (root / "go.mod").exists():
        checks.append(("go vet", ["go", "vet", "./..."]))
    if "Rust" in stack and shutil.which("cargo") and (root / "Cargo.toml").exists():
        checks.append(("cargo clippy", ["cargo", "clippy", "--quiet", "--message-format=short"]))
    if any(s in stack for s in ("C++", "C")) and shutil.which("cppcheck"):
        checks.append(("cppcheck", ["cppcheck", "--quiet", "--enable=warning,performance", str(root)]))

    for name, cmd in checks:
        used.append(name)
        try:
            proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=30)
            if proc.returncode != 0:
                lines = [ln.strip() for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()][:15]
                for idx, ln in enumerate(lines, 1):
                    findings.append(make_finding(
                        fid=f"EXT-{idx:03d}",
                        severity="medium",
                        category="quality",
                        file=name,
                        line=1,
                        rule=f"EXTERNAL_{name.upper().replace(' ', '_')}",
                        message=ln[:200],
                    ))
        except Exception:
            pass
    return used, findings


def get_git_changed_files(root: Path, diff_ref: Optional[str] = None) -> Optional[set[str]]:
    """Return set of relative posix paths changed in git, or None if not a git repo."""
    if not root.is_dir() or not shutil.which("git"):
        return None
    if not (root / ".git").exists():
        return None
    changed: set[str] = set()
    cmds: List[List[str]] = []
    if diff_ref:
        cmds.append(["git", "diff", "--name-only", f"{diff_ref}...HEAD"])
        cmds.append(["git", "diff", "--name-only", diff_ref])
    else:
        cmds.append(["git", "diff", "--name-only"])
        cmds.append(["git", "diff", "--cached", "--name-only"])
        cmds.append(["git", "ls-files", "--others", "--exclude-standard"])
    for cmd in cmds:
        try:
            proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=15)
            if proc.returncode == 0:
                for ln in proc.stdout.splitlines():
                    p = ln.strip().replace("\\", "/")
                    if p:
                        changed.add(p)
        except Exception:
            continue
    return changed


def run_audit(
    target: str | Path,
    *,
    mode: str = "quick",
    only: Optional[List[str]] = None,
    run_external: bool = False,
    changed_only: bool = False,
    diff_ref: Optional[str] = None,
    record_db_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    root = Path(target).expanduser().resolve()
    scan = scan_project(root, max_depth=2, max_entries=40) if root.is_dir() else {"project_name": root.name, "tech_stack": []}
    stack = scan.get("tech_stack", [])

    if only:
        selected = [name.strip() for name in only if name.strip() in BUILTIN_AUDITORS]
    elif mode == "full":
        selected = [k for k in BUILTIN_AUDITORS if k != "skill_token_auditor"]
        if (root / "skills").is_dir():
            selected.append("skill_token_auditor")
    else:
        selected = list(QUICK_SET)
        if any(s in stack for s in ("React", "Next.js", "Vite", "Vue", "Svelte", "Tailwind CSS")):
            selected.extend(["frontend_auditor", "seo_a11y_auditor"])
        if "Docker" in stack or "GitHub Actions" in stack:
            selected.append("docker_infra_auditor")

    all_findings: List[Dict[str, Any]] = []
    sub_scores: Dict[str, int] = {}
    external_used: List[str] = []

    for name in selected:
        rep = BUILTIN_AUDITORS[name](root)
        sub_scores[name] = rep["score"]
        all_findings.extend(rep.get("findings", []))
        external_used.extend(rep.get("external_tools_used", []))

    if run_external and root.is_dir():
        ext_names, ext_findings = _run_optional_external_linters(root, stack)
        external_used.extend(ext_names)
        all_findings.extend(ext_findings)

    diff_meta: Dict[str, Any] = {}
    if changed_only or diff_ref:
        changed_set = get_git_changed_files(root, diff_ref=diff_ref)
        if changed_set is not None:
            all_findings = [
                f for f in all_findings if str(f.get("file") or "").replace("\\", "/") in changed_set
            ]
            diff_meta = {
                "diff_mode": diff_ref or "working-tree",
                "changed_files_count": len(changed_set),
            }

    extra_meta: Dict[str, Any] = {
        "mode": "only" if only else mode,
        "project_name": scan.get("project_name", root.name),
        "detected_stack": stack,
        "auditors_run": selected,
        "sub_scores": sub_scores,
    }
    extra_meta.update(diff_meta)

    merged = build_report(
        tool="audit_runner",
        target=root,
        findings=all_findings,
        external_tools_used=sorted(set(external_used)),
        extra=extra_meta,
    )

    if record_db_path is not None:
        try:
            from memory.brain_store import BrainStore

            BrainStore(record_db_path or None).record_audit_run(
                project_name=merged["project_name"],
                target_path=merged["target"],
                mode=merged["mode"],
                score=merged["score"],
                summary=merged["summary"],
                auditors_run=selected,
            )
        except Exception:
            pass

    return merged


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Unified multi-language static audit orchestrator")
    add_common_cli_args(p)
    p.add_argument("--quick", action="store_true", help="Run fast core auditors (default)")
    p.add_argument("--full", action="store_true", help="Run all applicable built-in auditors")
    p.add_argument("--only", default="", help="Comma-separated list of specific auditors to run")
    p.add_argument("--external", action="store_true", help="Also run detected local linters (ruff, go vet, cargo clippy)")
    p.add_argument("--changed-only", action="store_true", help="Report findings only on git working-tree/staged/untracked changed files")
    p.add_argument("--diff", dest="diff_ref", default=None, help="Report findings only on files changed since git ref (e.g. main, HEAD~1)")
    p.add_argument("--record", action="store_true", help="Force recording audit score history in brain.db")
    p.add_argument("--no-record", action="store_true", help="Skip automatic recording to brain.db")
    p.add_argument("--db", default=None, help="Override brain.db path when recording")
    args = p.parse_args(argv)

    mode = "full" if args.full else "quick"
    only_list = [x.strip() for x in args.only.split(",") if x.strip()] or None

    # Auto-record to brain.db if it already exists on disk (unless --no-record)
    rec_db: Optional[str | Path] = None
    if not args.no_record:
        if args.record or args.db:
            rec_db = args.db or ""
        else:
            from memory.brain_store import resolve_db_path

            default_db = resolve_db_path()
            if default_db.exists():
                rec_db = default_db

    rep = run_audit(
        args.target,
        mode=mode,
        only=only_list,
        run_external=args.external,
        changed_only=args.changed_only,
        diff_ref=args.diff_ref,
        record_db_path=rec_db,
    )
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

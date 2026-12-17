#!/usr/bin/env python3
"""
OpenAPI / Swagger API Contract Auditor (Pure Python stdlib).

Inspects OpenAPI JSON (and basic YAML) specifications for missing response
schemas, missing error definitions (4xx/5xx), missing security on mutating
endpoints (POST/PUT/PATCH/DELETE), and inconsistent REST path naming.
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

MUTATING_METHODS = {"post", "put", "patch", "delete"}
VERB_IN_PATH_RE = re.compile(r"/(?:get|create|update|delete|remove|fetch)[A-Z_-]")


def _audit_openapi_dict(rel: str, spec: Dict[str, Any], findings: List[Dict[str, Any]]) -> None:
    if not ("openapi" in spec or "swagger" in spec):
        return
    global_sec = spec.get("security")
    paths = spec.get("paths") or {}
    if not isinstance(paths, dict):
        return

    for route, ops in paths.items():
        if not isinstance(ops, dict):
            continue
        if VERB_IN_PATH_RE.search(route):
            findings.append(make_finding(
                fid="API-001", severity="low", category="api", file=rel, line=1,
                rule="REST_VERB_IN_PATH",
                message=f"Path `{route}` embeds an RPC verb instead of a noun resource.",
                suggestion="Use noun-based paths (e.g. `POST /orders`) with standard HTTP methods.",
            ))

        for method, op in ops.items():
            m = method.lower()
            if m not in {"get", "post", "put", "patch", "delete"} or not isinstance(op, dict):
                continue

            if not op.get("operationId"):
                findings.append(make_finding(
                    fid="API-002", severity="low", category="api", file=rel, line=1,
                    rule="MISSING_OPERATION_ID",
                    message=f"`{m.upper()} {route}` is missing `operationId`.",
                    suggestion="Add a deterministic operationId for clean typed SDK generation.",
                ))

            responses = op.get("responses") or {}
            if not responses:
                findings.append(make_finding(
                    fid="API-003", severity="high", category="api", file=rel, line=1,
                    rule="MISSING_RESPONSES",
                    message=f"`{m.upper()} {route}` defines no response schemas.",
                    suggestion="Define success (2xx) and error (4xx/5xx) responses.",
                ))
            else:
                has_error_resp = any(str(code).startswith(("4", "5")) or str(code) == "default" for code in responses)
                if not has_error_resp:
                    findings.append(make_finding(
                        fid="API-004", severity="medium", category="api", file=rel, line=1,
                        rule="MISSING_ERROR_RESPONSES",
                        message=f"`{m.upper()} {route}` only documents 2xx responses (no 4xx/5xx error catalog).",
                        suggestion="Document 400/401/404/422/500 responses with a shared ErrorEnvelope schema.",
                    ))

            if m in MUTATING_METHODS:
                op_sec = op.get("security", global_sec)
                if op_sec is None:
                    findings.append(make_finding(
                        fid="API-005", severity="high", category="api", file=rel, line=1,
                        rule="MUTATING_ENDPOINT_NO_AUTH",
                        message=f"Mutating endpoint `{m.upper()} {route}` has no security scheme defined.",
                        suggestion="Declare `security` globally or per-operation (or explicitly `security: []` if intentionally public).",
                    ))


def audit_api_contracts(target: str | Path) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    for fp, rel in iter_target_files(target, extensions={".json", ".yaml", ".yml"}):
        lname = fp.name.lower()
        if not any(k in lname for k in ("openapi", "swagger", "api-spec", "api_spec")):
            continue
        if fp.suffix.lower() == ".json":
            try:
                spec = json.loads(fp.read_text(encoding="utf-8-sig"))
                if isinstance(spec, dict):
                    _audit_openapi_dict(rel, spec, findings)
            except Exception as exc:
                findings.append(make_finding(
                    fid="API-000", severity="high", category="api", file=rel, line=1,
                    rule="INVALID_OPENAPI_JSON", message=f"Failed to parse OpenAPI JSON: {exc}",
                ))
        else:
            # Lightweight YAML heuristic without PyYAML dependency
            txt = fp.read_text(encoding="utf-8", errors="replace")
            if re.search(r"^(?:openapi|swagger)\s*:", txt, re.MULTILINE):
                if "securitySchemes:" not in txt and "securityDefinitions:" not in txt:
                    findings.append(make_finding(
                        fid="API-006", severity="medium", category="api", file=rel, line=1,
                        rule="MISSING_SECURITY_SCHEMES",
                        message="OpenAPI YAML defines no `securitySchemes` component.",
                        suggestion="Add Bearer/Cookie/API-Key definitions under `components.securitySchemes`.",
                    ))
                if not re.search(r"['\"]?(?:400|401|403|404|422|500)['\"]?\s*:", txt):
                    findings.append(make_finding(
                        fid="API-004", severity="medium", category="api", file=rel, line=1,
                        rule="MISSING_ERROR_RESPONSES",
                        message="OpenAPI YAML contains no 4xx/5xx error response definitions.",
                        suggestion="Document standard error responses.",
                    ))
    return build_report(tool="api_contract_auditor", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="OpenAPI / Swagger contract auditor")
    add_common_cli_args(p)
    args = p.parse_args(argv)

    rep = audit_api_contracts(args.target)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

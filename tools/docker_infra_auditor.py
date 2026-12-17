#!/usr/bin/env python3
"""
Docker, Docker Compose, GitHub Actions & Nginx Infrastructure Auditor.

Detects: root container execution, floating `:latest` base tags, missing
HEALTHCHECK, privileged mounts / exposed DB ports in Compose, overly broad
GitHub Actions permissions, unpinned action versions, and hardcoded secrets.
"""

from __future__ import annotations

import argparse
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


def _audit_dockerfile(rel: str, text: str, findings: List[Dict[str, Any]]) -> None:
    lines = text.splitlines()
    has_user = False
    has_healthcheck = False
    for ln, line in enumerate(lines, 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if re.match(r"(?i)^FROM\s+\S+:latest\b", s):
            findings.append(make_finding(
                fid="INF-001", severity="medium", category="infra", file=rel, line=ln,
                rule="DOCKER_FLOATING_LATEST", message="Base image uses mutable `:latest` tag.",
                suggestion="Pin a specific version or digest (e.g. `python:3.12-slim`).", snippet=s,
            ))
        if re.match(r"(?i)^USER\s+(?!root\b|0\b)\S+", s):
            has_user = True
        if re.match(r"(?i)^HEALTHCHECK\b", s):
            has_healthcheck = True
        if re.match(r"(?i)^ENV\s+\S*(?:PASSWORD|SECRET|API_KEY|TOKEN)\s*=", s):
            findings.append(make_finding(
                fid="INF-002", severity="critical", category="infra", file=rel, line=ln,
                rule="DOCKER_HARDCODED_SECRET_ENV", message="Secret baked into Dockerfile ENV layer.",
                suggestion="Inject secrets at runtime via env/secret mounts, never in image layers.", snippet=s.split("=")[0] + "=***",
            ))

    if not has_user:
        findings.append(make_finding(
            fid="INF-003", severity="high", category="infra", file=rel, line=1,
            rule="DOCKER_ROOT_USER", message="Dockerfile does not switch to a non-root USER.",
            suggestion="Create an unprivileged system user and add `USER app` before CMD/ENTRYPOINT.",
        ))
    if not has_healthcheck:
        findings.append(make_finding(
            fid="INF-004", severity="low", category="infra", file=rel, line=1,
            rule="DOCKER_MISSING_HEALTHCHECK", message="Dockerfile defines no HEALTHCHECK instruction.",
            suggestion="Add a HEALTHCHECK hitting `/health/ready` or equivalent.",
        ))


def _audit_compose(rel: str, text: str, findings: List[Dict[str, Any]]) -> None:
    for ln, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if re.search(r"privileged\s*:\s*true", s, re.IGNORECASE):
            findings.append(make_finding(
                fid="INF-005", severity="critical", category="infra", file=rel, line=ln,
                rule="COMPOSE_PRIVILEGED_CONTAINER", message="Container runs in `privileged: true` mode.",
                suggestion="Drop privileged mode and grant only the exact Linux capability required.", snippet=s,
            ))
        if "/var/run/docker.sock" in s:
            findings.append(make_finding(
                fid="INF-006", severity="high", category="infra", file=rel, line=ln,
                rule="COMPOSE_DOCKER_SOCKET_MOUNT", message="Docker daemon socket mounted into container (host root equivalent).",
                suggestion="Avoid mounting docker.sock unless running a dedicated isolated socket proxy.", snippet=s,
            ))
        if re.search(r"""['"]?(?:5432|3306|6379|27017):(?:5432|3306|6379|27017)['"]?""", s) and "127.0.0.1" not in s:
            findings.append(make_finding(
                fid="INF-007", severity="high", category="infra", file=rel, line=ln,
                rule="COMPOSE_EXPOSED_DB_PORT", message="Database/cache port bound to all interfaces (0.0.0.0).",
                suggestion="Bind to `127.0.0.1:<port>:<port>` or keep internal to a private Docker network.", snippet=s,
            ))


def _audit_github_workflow(rel: str, text: str, findings: List[Dict[str, Any]]) -> None:
    for ln, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if re.search(r"permissions\s*:\s*write-all", s, re.IGNORECASE):
            findings.append(make_finding(
                fid="INF-008", severity="high", category="infra", file=rel, line=ln,
                rule="GHA_WRITE_ALL_PERMISSIONS", message="GitHub Actions workflow requests `permissions: write-all`.",
                suggestion="Use minimal `permissions: { contents: read }` and escalate per job only when needed.", snippet=s,
            ))
        if re.search(r"uses\s*:\s*[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+@(?:main|master|latest)\b", s):
            findings.append(make_finding(
                fid="INF-009", severity="medium", category="infra", file=rel, line=ln,
                rule="GHA_UNPINNED_ACTION", message="GitHub Action pinned to mutable branch (`@main`/`@master`).",
                suggestion="Pin actions to an immutable commit SHA or signed major release tag.", snippet=s,
            ))


def audit_docker_infra(target: str | Path) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    for fp, rel in iter_target_files(target):
        lname = fp.name.lower()
        if lname == "dockerfile" or lname.startswith("dockerfile.") or lname.endswith(".dockerfile"):
            _audit_dockerfile(rel, fp.read_text(encoding="utf-8", errors="replace"), findings)
        elif "docker-compose" in lname and lname.endswith((".yml", ".yaml")):
            _audit_compose(rel, fp.read_text(encoding="utf-8", errors="replace"), findings)
        elif ".github/workflows/" in rel and lname.endswith((".yml", ".yaml")):
            _audit_github_workflow(rel, fp.read_text(encoding="utf-8", errors="replace"), findings)
        elif lname.endswith(".conf") and "nginx" in (rel.lower()):
            txt = fp.read_text(encoding="utf-8", errors="replace")
            if "server_tokens off" not in txt:
                findings.append(make_finding(
                    fid="INF-010", severity="low", category="infra", file=rel, line=1,
                    rule="NGINX_SERVER_TOKENS", message="Nginx config does not set `server_tokens off;`.",
                    suggestion="Add `server_tokens off;` inside `http {}` to hide server version.",
                ))
    return build_report(tool="docker_infra_auditor", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Docker, Compose, GitHub Actions & Nginx infra auditor")
    add_common_cli_args(p)
    args = p.parse_args(argv)

    rep = audit_docker_infra(args.target)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

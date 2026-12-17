---
name: full-audit
description: Run multi-language static security, secret, quality, dependency, SQL, API, infra, a11y, and architecture auditors via audit_runner.py and produce a prioritized remediation plan.
---

# Workflow: `/full-audit`

1. Run `python tools/audit_runner.py . --full --record --format markdown`.
2. Group all findings strictly by `critical` -> `high` -> `medium` -> `low` with exact `file:line` references.
3. Activate matching domain skills (`security-auditor`, `sql-database-architect`, `docker_infra`, `accessibility-a11y`, `qa-code-reviewer`) to patch blockers and high-severity defects.
4. Re-run `python tools/audit_runner.py . --full --fail-on high` and verify score improvement and exit code `0`.

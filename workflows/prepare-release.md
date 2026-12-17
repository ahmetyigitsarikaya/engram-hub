---
name: prepare-release
description: Pre-release quality gate verifying tests, secrets, SAST security, license compliance, skill integrity, SemVer VERSION sync, and CHANGELOG.md readiness.
---

# Workflow: `/prepare-release`

1. Load `skills/git-release-engineering/SKILL.md` and `skills/qa-code-reviewer/SKILL.md`.
2. Run `python tools/secret_scanner.py . --fail-on high`, `python tools/license_compliance_auditor.py . --fail-on high`, and `python tools/audit_runner.py . --full --fail-on critical`.
3. Execute full unit/integration test suite and production build cleanly (`exit 0`).
4. Verify `VERSION`, `CHANGELOG.md`, `README.md`, and `git status --short` are clean and aligned before tagging `v<VERSION>`.

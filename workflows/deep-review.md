---
name: deep-review
description: Comprehensive multi-lens pre-release audit covering code quality, security (OWASP), performance, accessibility/UI craft, and test verification.
---

# Workflow: `/deep-review`

Use this workflow before merging a major PR, cutting a release, or auditing an inherited codebase.

## Steps

1. **Baseline Scan**
   - Run `python tools/project_scanner.py .` to map entrypoints, stack, and key surfaces.
   - Pack a lean review context if delegating parallel audit lenses (`python tools/context_packer.py --task "deep audit" --skills security-auditor,qa-code-reviewer,performance-optimizer`).

2. **Four Independent Audit Lenses**
   - **Security (`skills/security-auditor/SKILL.md`)**: Trust boundaries, authn/authz (BOLA/IDOR), injection sinks (SQL/shell/XSS/SSRF), CORS/CSRF, and secret scan.
   - **Correctness & Maintainability (`skills/qa-code-reviewer/SKILL.md` + `skills/testing-strategy/SKILL.md`)**: Edge cases, contract alignment, dead code, test determinism.
   - **Performance (`skills/performance-optimizer/SKILL.md` + `skills/database-migrations/SKILL.md`)**: N+1 queries, missing indexes, bundle bloat, unbounded memory caches, render loops.
   - **Frontend & SEO (`tools/frontend_auditor.py` + `skills/frontend-craft/SKILL.md` + `skills/seo-growth/SKILL.md`)**: AI-slop, contrast/a11y, semantic HTML, meta/JSON-LD.

3. **Fresh Execution Evidence**
   - Execute full test suite, typechecker, linter, and production build; record exact commands and exit codes.

4. **Prioritized Action Report**
   - Group findings strictly into **Blocker**, **Major**, and **Minor** with exact `file:line` references and smallest effective fixes.

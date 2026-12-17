---
name: build-project
description: End-to-end greenfield project workflow: scan context -> recall brain -> freeze architecture & API contracts -> build backend, frontend, SEO -> run security & QA verification gate.
---

# Workflow: `/build-project`

Use this workflow when building a new application or major full-stack feature from scratch.

## Steps

1. **Workspace & Memory Discovery**
   - Run `python tools/project_scanner.py .` to map any existing files and dependencies.
   - Query `agent-brain` (`list_memories(category="preference")` and `search_memory` with the project domain) to apply standing user design/stack preferences and recall reusable modules.

2. **Architecture & Contract Freeze (`orchestrator/MASTER_ORCHESTRATOR.md`)**
   - Define the 5-line Frontend Direction Contract (`skills/frontend-craft/SKILL.md`).
   - Define the database schema (`skills/database-migrations/SKILL.md`) and freeze the Frontend <-> Backend API Contract (`orchestrator/SUBAGENT_PROTOCOL.md`).

3. **Backend & Data Implementation**
   - Activate `skills/backend-architect/SKILL.md` and `skills/database-migrations/SKILL.md`.
   - Activate secondary specialists when signals exist: `security-auditor` (auth/RBAC/webhooks/SSRF/uploads), `observability-sre` (logging/metrics/health), `devops-infra` (Docker/Compose/CI).
   - Build layered routes, services, repositories, typed DTOs, error envelopes, and initial migrations.
   - Document endpoints following `skills/api-docs-openapi/SKILL.md`.

4. **Frontend, Copy & SEO Implementation**
   - Activate `skills/frontend-craft/SKILL.md`, `skills/humanizer-copy/SKILL.md`, `skills/ui-motion-microinteractions/SKILL.md`, and `skills/seo-growth/SKILL.md`.
   - Activate `accessibility-a11y` for interactive apps/dashboards and `i18n-localization` when multi-language (e.g. TR/EN) support is required.
   - Implement semantic tokens, accessible components, crisp dark/light themes, real product copy, and structured metadata/JSON-LD.
   - Sync typed API client and env hygiene via `skills/fullstack-integrator/SKILL.md`.

5. **Security & QA Verification Gate**
   - Run `python tools/frontend_auditor.py <frontend_dir> --fail-on-critical` and `python tools/audit_runner.py . --full --fail-on high`.
   - Activate `skills/security-auditor/SKILL.md` and `skills/qa-code-reviewer/SKILL.md`.
   - Execute fresh tests, typecheck, lint, and production build commands and confirm exit code `0`.

6. **Brain Last Gate (Mandatory Closing Step)**
   - Before final handoff, persist at least one reusable asset (design tokens, security/auth helper, or architecture decision) to `agent-brain` via `save_memory` (and `link_memories` when related) following `skills/memory-curator/SKILL.md`.

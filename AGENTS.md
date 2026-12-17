---
description: Global entry point and skill routing table for the engram-hub multi-agent ecosystem.
---

# engram-hub — Global Agent Operating Rules

Keep context lean. Never load every skill at once; activate only the skills required for the active task via progressive disclosure.

## 1. Non-Negotiable Core Laws
1. **Brain First, Brain Last**: Before starting non-trivial architecture, UI, or cross-project work, query `agent-brain` (`search_memory` / `recall_project`). After solving a reusable pattern, design token set, or non-obvious bugfix, persist it via `memory-curator`.
2. **Evidence Before Claims**: Never claim tests pass, builds succeed, or bugs are fixed without executing the fresh verification command in the current turn and inspecting its exit code and output.
3. **Root Cause Before Fixes**: Never apply speculative patches to symptoms. Reproduce, isolate boundaries, and prove the root cause first (`debugger-rootcause`).
4. **Anti-AI-Slop Mandate**: For any UI or user-facing copy, reject generic purple/violet gradients, glowing orbs, symmetrical 3-card clichés, emoji-decorated labels, and hype vocabulary (`frontend-craft` + `humanizer-copy`).
5. **Two-Plane Discipline**: For multi-domain tasks (e.g., Backend + Frontend + QA), follow `orchestrator/MASTER_ORCHESTRATOR.md` and pass explicit contracts defined in `orchestrator/SUBAGENT_PROTOCOL.md`.

## 2. Skill Routing Table

| Task Signal / Domain | Primary Skill (`skills/<name>/SKILL.md`) | Companion Skills |
| :--- | :--- | :--- |
| UI design, layout, CSS/Tailwind, dark/light themes | `frontend-craft` | `humanizer-copy`, `ui-motion-microinteractions` |
| Animations, transitions, hover/tap feedback | `ui-motion-microinteractions` | `frontend-craft` |
| Headlines, empty states, microcopy, README prose | `humanizer-copy` | `frontend-craft` |
| API design, services, auth, caching, layering | `backend-architect` | `database-migrations`, `api-docs-openapi` |
| Frontend <-> Backend types, env, E2E data flow | `fullstack-integrator` | `backend-architect`, `frontend-craft` |
| Schema changes, indexes, migrations, N+1 queries | `database-migrations` | `backend-architect`, `performance-optimizer` |
| Metadata, JSON-LD, OpenGraph, semantic HTML, CWV | `seo-growth` | `frontend-craft`, `performance-optimizer` |
| Threat modeling, OWASP, auth/XSS/SQLi/secrets | `security-auditor` | `qa-code-reviewer` |
| Docker, Compose, CI/CD, Nginx/Caddy, Linux deploy | `devops-infra` | `security-auditor` |
| Bugs, test failures, crashes, stack traces | `debugger-rootcause` | `testing-strategy` |
| Pre-merge review, edge cases, lint/type/build gate | `qa-code-reviewer` | `security-auditor`, `testing-strategy` |
| Unit, integration, contract, and E2E test suites | `testing-strategy` | `qa-code-reviewer` |
| Bundle size, re-renders, memory leaks, slow queries | `performance-optimizer` | `database-migrations`, `frontend-craft` |
| OpenAPI 3.1 specs, API examples, error catalogs | `api-docs-openapi` | `backend-architect` |
| Legacy cleanup, complexity reduction, modularization | `refactoring-clean-code` | `testing-strategy`, `qa-code-reviewer` |
| Saving/recalling cross-project patterns & decisions | `memory-curator` | *(any active skill)* |

## 3. Core Ecosystem Paths
- **Orchestrator**: `orchestrator/MASTER_ORCHESTRATOR.md` & `orchestrator/SUBAGENT_PROTOCOL.md`
- **Persistent Memory**: `memory/memory_cli.py` (CLI) & `memory/mcp_server.py` (MCP stdio server)
- **Utilities**: `tools/project_scanner.py`, `tools/pattern_extractor.py`, `tools/frontend_auditor.py`, `tools/context_packer.py`
- **Workflows**: `workflows/build-project.md`, `save-to-brain.md`, `reuse-from-brain.md`, `polish-frontend.md`, `deep-review.md`

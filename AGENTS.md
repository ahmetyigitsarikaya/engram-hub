---
description: Compact global entry point and two-layer routing pointer for engram-hub v2.1.0.
---

# engram-hub — Global Agent Operating Rules

Keep context lean. Never load all 38 skills at once; activate only the skills matching the active language or domain via progressive disclosure. For the complete trigger, language, and priority matrix, consult `orchestrator/ROUTING_INDEX.md`.

## 1. Non-Negotiable Core Laws
1. **Brain First, Brain Last**: Before starting non-trivial architecture, debugging, or cross-project work, query `agent-brain` (`search_memory` / `recall_project`). **Before final delivery** of any non-trivial feature, project, or root-cause fix, persist at least one reusable pattern, design token set, security module, or bugfix via `agent-brain/save_memory` (redacting secrets first).
2. **Evidence Before Claims**: Never claim tests pass, builds succeed, audits are clean, or bugs are fixed without executing the fresh verification command in the current turn and inspecting its exit code and output.
3. **Root Cause Before Fixes**: Never apply speculative patches to symptoms. Reproduce, instrument boundaries, and prove the root cause first (`debugger-rootcause`).
4. **Anti-AI-Slop Mandate**: Reject generic purple/violet gradients, glow blobs, symmetrical 3-card clichés, emoji-decorated UI labels, and hype prose (`frontend-craft` + `humanizer-copy`).
5. **Two-Plane Discipline**: For multi-domain tasks, follow `orchestrator/MASTER_ORCHESTRATOR.md` and pass explicit contracts defined in `orchestrator/SUBAGENT_PROTOCOL.md`.

## 2. Category-Level Skill Routing (Details in `orchestrator/ROUTING_INDEX.md`)

| Domain / Stack Signal | Primary Skills (`skills/<name>/SKILL.md`) |
| :--- | :--- |
| **Web UI, Design, Motion, Copy, A11y, i18n** | `frontend-craft`, `ui-motion-microinteractions`, `humanizer-copy`, `accessibility-a11y`, `seo-growth`, `i18n-localization` |
| **Backend, API, Full-Stack & Databases** | `backend-architect`, `fullstack-integrator`, `sql-database-architect`, `database-migrations`, `api-docs-openapi` |
| **Language & Runtime Specialists** | `python-systems-craft`, `typescript-node-craft`, `rust-systems-craft`, `cpp-modern-systems`, `go-concurrency-craft`, `csharp-dotnet-craft`, `php-modern-backend` |
| **Mobile, Desktop, Game & Embedded** | `mobile-crossplatform`, `desktop-app-craft`, `game-dev-graphics`, `embedded-iot-basics` |
| **AI/ML, LLM/RAG & Data Pipelines** | `ai-ml-engineering`, `llm-rag-agent-builder`, `data-engineering-etl` |
| **Security, Cloud, SRE & Release** | `security-auditor`, `devops-infra`, `cloud-linux-networking`, `observability-sre`, `git-release-engineering` |
| **Quality, Debugging, Architecture & Docs** | `debugger-rootcause`, `qa-code-reviewer`, `testing-strategy`, `performance-optimizer`, `refactoring-clean-code`, `software-architecture-adr`, `tech-writing-docs`, `memory-curator` |

## 3. Core Ecosystem Entrypoints
- **Unified CLI**: `python engram_cli.py` (`scan`, `audit`, `recommend`, `profile`, `blueprint`, `brain`, `hub`, `hook`, `export-ide`, `doctor`, `update`)
- **Orchestrator & Routing**: `orchestrator/MASTER_ORCHESTRATOR.md`, `SUBAGENT_PROTOCOL.md`, `ROUTING_INDEX.md`
- **Multi-Language Audits**: `tools/audit_runner.py` (JSON / Markdown / SARIF, `--changed-only` / `--diff`, `.engram.json`, `# engram-ignore`) + 12 specialized static auditors
- **Persistent Memory & MCP**: `memory/memory_cli.py` & `memory/mcp_server.py` (SQLite + Hybrid FTS5/Semantic + `memory_links` + `audit_runs`)
- **Profiles & Workflows**: `profiles/*.json` (9 curated profiles) & `workflows/*.md` (11 slash workflows)

## Active Profile (`all`)
- `accessibility-a11y`
- `ai-ml-engineering`
- `api-docs-openapi`
- `backend-architect`
- `cloud-linux-networking`
- `cpp-modern-systems`
- `csharp-dotnet-craft`
- `data-engineering-etl`
- `database-migrations`
- `debugger-rootcause`
- `desktop-app-craft`
- `devops-infra`
- `embedded-iot-basics`
- `frontend-craft`
- `fullstack-integrator`
- `game-dev-graphics`
- `git-release-engineering`
- `go-concurrency-craft`
- `humanizer-copy`
- `i18n-localization`
- `llm-rag-agent-builder`
- `memory-curator`
- `mobile-crossplatform`
- `observability-sre`
- `performance-optimizer`
- `php-modern-backend`
- `python-systems-craft`
- `qa-code-reviewer`
- `refactoring-clean-code`
- `rust-systems-craft`
- `security-auditor`
- `seo-growth`
- `software-architecture-adr`
- `sql-database-architect`
- `tech-writing-docs`
- `testing-strategy`
- `typescript-node-craft`
- `ui-motion-microinteractions`

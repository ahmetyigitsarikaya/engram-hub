# engram-hub — Full Skill Routing Index (40 Skills)

Use this matrix for deterministic progressive-disclosure skill selection across all programming languages, platforms, and engineering disciplines.

## 1. Web, UI, Accessibility & Content Craft (6)

| Skill | Priority | Triggers / Signals | Companion Skills |
| :--- | :--- | :--- | :--- |
| `frontend-craft` | critical | ui, design, layout, tailwind, css, dark mode, dashboard, landing | `humanizer-copy`, `ui-motion-microinteractions`, `accessibility-a11y` |
| `ui-motion-microinteractions` | medium | animation, motion, transition, framer motion, hover, keyframe | `frontend-craft` |
| `humanizer-copy` | high | copy, microcopy, headline, empty state, error message, wording | `frontend-craft`, `tech-writing-docs` |
| `accessibility-a11y` | high | a11y, wcag, aria, keyboard nav, focus trap, screen reader, contrast | `frontend-craft`, `seo-growth` |
| `seo-growth` | medium | seo, meta, opengraph, json-ld, sitemap, robots, core web vitals | `frontend-craft`, `performance-optimizer` |
| `i18n-localization` | medium | i18n, l10n, localization, rtl, pluralization, timezone, currency, unicode | `frontend-craft`, `backend-architect` |

## 2. Language & Runtime Specialists (9)

| Skill | Priority | Triggers / Signals | Companion Skills |
| :--- | :--- | :--- | :--- |
| `python-systems-craft` | high | python, pyproject, uv, mypy, pyright, asyncio, fastapi, django, gil | `backend-architect`, `testing-strategy` |
| `typescript-node-craft` | high | typescript, node, bun, esm, cjs, zod, tsconfig, strict types | `fullstack-integrator`, `testing-strategy` |
| `rust-systems-craft` | high | rust, cargo, tokio, ownership, lifetime, unsafe, clippy, miri, cargo-audit, ffi | `performance-optimizer`, `security-auditor`, `c-systems-security` |
| `cpp-modern-systems` | high | c++, cpp, cmake, raii, smart pointer, asan, ubsan, tsan, cert-cpp, cache locality | `performance-optimizer`, `game-dev-graphics`, `c-systems-security` |
| `c-systems-security` | high | c language, c11, c17, c23, cert-c, malloc, buffer overflow, format string, ffi, posix | `cpp-modern-systems`, `rust-systems-craft`, `security-auditor` |
| `go-concurrency-craft` | high | golang, go, goroutine, channel, context, race detector, go vet | `backend-architect`, `cloud-linux-networking` |
| `csharp-dotnet-craft` | high | c#, dotnet, aspnet, ef core, maui, span, async await, dependency injection | `backend-architect`, `desktop-app-craft` |
| `php-modern-backend` | high | php, pdo, composer, laravel, symfony, phpstan, csrf, session | `security-auditor`, `sql-database-architect` |
| `sql-database-architect` | high | postgres, postgis, sqlite, fts5, mysql, redis, mongodb, explain analyze, index | `database-migrations`, `performance-optimizer` |

## 3. Backend, API, Data & Architecture (5)

| Skill | Priority | Triggers / Signals | Companion Skills |
| :--- | :--- | :--- | :--- |
| `backend-architect` | high | backend, api, rest, auth, cache, layered architecture, service | `sql-database-architect`, `api-docs-openapi` |
| `fullstack-integrator` | high | fullstack, contract, api client, cors, env, end-to-end types | `backend-architect`, `frontend-craft` |
| `database-migrations` | high | migration, schema, alembic, prisma, zero-downtime, expand-contract | `sql-database-architect`, `backend-architect` |
| `api-docs-openapi` | medium | openapi, swagger, api docs, sdk generation, webhook spec | `backend-architect`, `fullstack-integrator` |
| `software-architecture-adr` | high | adr, architecture decision, modular monolith, microservice, bounded context, c4 | `backend-architect`, `memory-curator` |

## 4. Specialized Engineering Domains (9)

| Skill | Priority | Triggers / Signals | Companion Skills |
| :--- | :--- | :--- | :--- |
| `mobile-crossplatform` | high | react native, expo, flutter, ios, android, offline-first, mobile fps | `frontend-craft`, `security-auditor` |
| `desktop-app-craft` | high | tauri, qt, pyside6, electron, webview2, ipc, system tray, auto-update | `security-auditor`, `rust-systems-craft` |
| `ai-ml-engineering` | high | pytorch, vram, quantization, lora, qlora, training, inference, whisper, vision | `python-systems-craft`, `performance-optimizer` |
| `llm-rag-agent-builder` | high | llm, rag, embeddings, chunking, function calling, structured output, evals | `security-auditor`, `python-systems-craft` |
| `game-dev-graphics` | high | game loop, ecs, vulkan, dx12, webgpu, shader, physics, frame pacing | `cpp-modern-systems`, `performance-optimizer` |
| `data-engineering-etl` | medium | etl, elt, pipeline, parquet, arrow, streaming, batch, data quality, idempotent | `sql-database-architect`, `python-systems-craft` |
| `embedded-iot-basics` | medium | embedded, firmware, rtos, mqtt, uart, spi, no_std, heapless, ota | `cpp-modern-systems`, `rust-systems-craft` |
| `cloud-linux-networking` | high | linux, systemd, nginx, caddy, tls, dns, firewall, kvm, firecracker, tcp | `devops-infra`, `security-auditor` |
| `observability-sre` | high | logging, opentelemetry, metrics, slo, health probe, graceful shutdown, runbook | `devops-infra`, `cloud-linux-networking` |

## 5. Security, DevOps, Quality, Debugging & Memory (11)

| Skill | Priority | Triggers / Signals | Companion Skills |
| :--- | :--- | :--- | :--- |
| `intent-clarifier` | critical | clarify, requirements, ambiguous, scope, plan, understand user, discovery | `software-architecture-adr`, `memory-curator` |
| `security-auditor` | critical | security, owasp, audit, xss, sqli, csrf, ssrf, secrets, threat model | `qa-code-reviewer` |
| `devops-infra` | medium | docker, dockerfile, compose, ci/cd, github actions, deploy | `cloud-linux-networking`, `security-auditor` |
| `git-release-engineering` | medium | release, semver, changelog, conventional commits, branch, rollback, ci matrix | `devops-infra`, `qa-code-reviewer` |
| `debugger-rootcause` | critical | debug, bug, error, crash, stack trace, failing test, root cause | `testing-strategy`, `memory-curator` |
| `qa-code-reviewer` | critical | review, qa, quality, verify, pr review, release gate | `security-auditor`, `testing-strategy` |
| `testing-strategy` | high | test, pytest, vitest, jest, playwright, tdd, coverage, regression | `qa-code-reviewer` |
| `performance-optimizer` | medium | performance, slow, optimize, bundle, re-render, memory leak, n+1, latency | `sql-database-architect`, `frontend-craft` |
| `refactoring-clean-code` | medium | refactor, clean code, tech debt, simplify, modularize, dead code | `testing-strategy`, `qa-code-reviewer` |
| `tech-writing-docs` | medium | readme, docs, documentation, installation guide, api guide, changelog | `humanizer-copy` |
| `memory-curator` | high | remember, save to brain, recall, memory, reuse from project, hafiza | *(any active skill)* |

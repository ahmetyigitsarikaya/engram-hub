# engram-hub

Local-first hub for **AI agent skills (`SKILL.md`)**, **persistent SQLite FTS5 memory (Model Context Protocol / MCP)**, **multi-agent workflow orchestration**, and **zero-git GitHub installs** — built for [Antigravity](https://github.com/ahmetyigitsarikaya/engram-hub) with pre-install static security scanning.

[![Version](https://img.shields.io/badge/version-v2.7.0-111317?style=flat-square&labelColor=08090B)](https://github.com/ahmetyigitsarikaya/engram-hub/releases/tag/v2.7.0)
[![License: MIT](https://img.shields.io/badge/license-MIT-22C55E?style=flat-square&labelColor=08090B)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-38BDF8?style=flat-square&labelColor=08090B)](./requirements.txt)
[![MCP 2025-03-26](https://img.shields.io/badge/MCP-2025--03--26%20stdio-F4F5F7?style=flat-square&labelColor=08090B)](./memory/mcp_server.py)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-38BDF8?style=flat-square&labelColor=08090B)](./CONTRIBUTING.md)

---

## What is engram-hub?

`engram-hub` is a local-first developer workbench and reusable engineering ecosystem for AI coding agents. Instead of repeating architecture rules, UI design standards, or cross-project lessons in every chat session, `engram-hub` packages them into a single, versioned local workspace:

- **Persistent Cross-Project Brain (MCP + CLI):** Zero-dependency Python **SQLite + FTS5 (BM25)** memory store with Turkish/English diacritic normalization, partial-token matching, smart deduplication, cross-project recall (`recall_project`), and a lightweight `memory_links` knowledge graph (`depends_on`, `pairs_with`, `evolved_from`).
- **Modular `SKILL.md` Library (40 Official Skills + 9 Profiles):** Two-layer routing (`AGENTS.md` + `orchestrator/ROUTING_INDEX.md`) and 9 curated profiles (`fullstack-web`, `systems-cpp-rust`, `ai-ml-python`, `cloud-go-devops`, `mobile-desktop`, `game-dev-graphics`, `security-audit`, `minimal-core`, `all`) spanning Python, TypeScript/Node, Rust, Modern C++, Go, C#/.NET, PHP, SQL, Mobile, Desktop, AI/ML, LLM/RAG, Game Dev, Cloud/Linux, SRE, A11y, i18n, ETL, and Embedded/IoT.
- **17 Multi-Language Auditors & CLI Tools (JSON / Markdown / SARIF 2.1.0):** `tools/audit_runner.py` orchestrates secret scanning, multi-language SAST, dependency/license checks, SQL/OpenAPI/Docker/SEO/A11y/circular-dependency audits, stack recommendation, and optional local linters—plus unified `engram_cli.py`, Git pre-commit hooks, and Cursor/Claude Code export.
- **Local Web Hub, Audit Center & MCP Playground (`python hub.py`):** Pre-built React + TypeScript + Tailwind UI served by FastAPI on `127.0.0.1` — **no Node.js or `git` required at runtime**. Includes Audit Center (SARIF export + `audit_runs` trend history), live stdio MCP Playground (13 MCP tools), interactive SVG `memory_links` graph, `SKILL.md` editor with token badges, and `Ctrl+K` command palette.
- **Zero-Git GitHub Store & Self-Updater:** Install skills, tools, workflows, MCP servers, or curated bundles from GitHub repo URLs, subfolder URLs (`/tree/...`), raw `SKILL.md` links, or local `.zip` archives without `git`. Check and apply GitHub Release updates with automatic `brain.db` backup and rollback snapshots.
- **Pre-Install Static Security Scanner:** Inspects every external package before installation for prompt injection, hidden zero-width/bidi Unicode smuggling, credential exfiltration instructions, and dangerous Python AST calls (`eval`, `exec`, `subprocess(..., shell=True)`, outbound network, path traversal).
- **Pure-Python Antigravity Installer & Doctor (`install.py` / `update.py`):** Cross-platform interactive wizard (no PowerShell execution-policy or UTF-8 BOM issues) that safely merges `mcp_config.json`, registers `skills.json` with native `exclude` support, injects marked `GEMINI.md` rules without touching user content, and runs live MCP handshake diagnostics.

---

## Architecture Overview

```mermaid
flowchart LR
    Agent["Antigravity / AI Coding Agent"]
    Rules["AGENTS.md & GEMINI.md\n(Routing + Core Laws)"]
    Orch["orchestrator/\nMASTER_ORCHESTRATOR & SUBAGENT_PROTOCOL"]
    Skills["skills/* (40 SKILL.md)\nworkflows/* (11 Slash Flows)"]
    MCP["memory/mcp_server.py\n(Stdio JSON-RPC 2.0 · 13 Tools)"]
    Brain[("~/.agent-brain/brain.db\nSQLite WAL + FTS5 + Hybrid Search")]
    Hub["hub.py -> FastAPI (127.0.0.1)\n+ Pre-built React/Vite UI"]
    Gate["hub/backend/security_scanner.py\n+ github_engine.py (Zero-Git)"]
    Reg["registry/catalog.json\n(526 Packages + 12 Bundles)"]

    Agent --> Rules
    Agent --> Orch
    Agent --> Skills
    Agent <--> MCP
    MCP <--> Brain
    Hub <--> Brain
    Hub --> Gate
    Gate <--> Reg
    Hub --> Skills
```

---

## Quick Start

### Option A — Install from PyPI (Recommended, One Command)
```bash
pipx install engram-hub
# or: pip install engram-hub

engram-hub install --yes
engram-hub hub
```

### Option B — Clone with Git
```bash
git clone https://github.com/ahmetyigitsarikaya/engram-hub.git
cd engram-hub
```

### Option C — Zero-Git (Download Release ZIP)
1. Download the latest `Source code (zip)` from [Releases](https://github.com/ahmetyigitsarikaya/engram-hub/releases).
2. Extract it anywhere on disk and open a terminal inside the folder.

### 1. Wire into Antigravity (Pure Python stdlib)
```bash
# Interactive setup wizard (auto-detects ~/.gemini/config/)
python install.py

# Or install non-interactively with defaults (register mode)
python install.py --yes

# Verify JSONs, BOM, brain.db, and live MCP stdio handshake
python install.py --doctor
```

### 2. Launch the Local Visual Hub (No Node.js Required)
```bash
python -m pip install -r requirements.txt
python hub.py
```
`hub.py` allocates a free localhost port on `127.0.0.1`, generates a per-session `X-Hub-Token`, serves the pre-built production UI, and opens your browser automatically. Supported flags: `--port <N>`, `--no-browser`, `--dev`.

### 3. Update Later (Zero-Git or Local)
```bash
# Check & apply latest GitHub Release without git (auto-backups & rollback)
python update.py --github

# Sync Antigravity after manual/git updates (or relocating folder)
python update.py
python update.py --dry-run
```

### 4. Unified CLI (`engram_cli.py`) & Profiles
```bash
python engram_cli.py recommend .                           # Detect stack & recommend profile
python engram_cli.py profile set fullstack-web             # Activate profile in Antigravity
python engram_cli.py audit . --full --format sarif         # Multi-language audit -> SARIF 2.1.0
python engram_cli.py hook install .                        # Install pre-commit secret + SAST hook
python engram_cli.py export-ide --ide cursor --profile all # Export rules for Cursor / Claude / AGENTS.md
```

---

## Repository Structure

```text
engram-hub/
├── AGENTS.md                       # Compact global rules & two-layer routing pointer
├── VERSION                         # Semantic version (2.7.0)
├── pyproject.toml                  # PEP 621 PyPI package & `engram-hub` CLI entrypoint
├── engram_cli.py                   # Unified CLI (scan, audit, recommend, profile, brain, hub, hook, export-ide)
├── installer_core.py               # Pure-Python install, update, profile, doctor & uninstall engine
├── install.py / update.py          # Interactive installer & one-command updater (--profile)
├── hub.py                          # Local-only Hub launcher (127.0.0.1)
├── config/hub_config.json          # GitHub repo, branch & extra registry URLs
├── orchestrator/
│   ├── MASTER_ORCHESTRATOR.md      # Two-Plane (Plan -> Execute -> Verify) protocol
│   ├── ROUTING_INDEX.md            # Full 40-skill trigger, language & priority matrix
│   └── SUBAGENT_PROTOCOL.md        # Handoff envelopes, API contracts & QA gates
├── profiles/                       # 9 smart skill & auditor profiles (*.json)
├── memory/
│   ├── brain_store.py              # SQLite + FTS5 (BM25), TR/EN norm, memory_links & audit_runs
│   ├── memory_cli.py               # Single-line CLI (--json & human output)
│   └── mcp_server.py               # Standalone stdio JSON-RPC 2.0 MCP server (13 tools)
├── hub/
│   ├── backend/                    # FastAPI API, Zero-Git GitHub engine, Audit API & Security Scanner
│   └── frontend/                   # React + TypeScript + Tailwind UI + Audit Center (pre-built dist/)
├── registry/
│   ├── catalog.json                # 526 official & verified community packages + 12 bundles
│   └── schema.json                 # Strict JSON Schema validated in CI
├── skills/                         # 40 official skills (SKILL.md + references/ + templates/)
├── tools/                          # 17 Python stdlib CLI utilities & multi-language auditors
├── workflows/                      # 11 multi-agent slash workflows
├── tests/                          # Unit, CLI, MCP stdio, auditor, profile, installer, security & Hub API tests
└── .github/workflows/              # Automated registry validation, skill/secret audit & test CI
```

---

## Included Skills, Tools, Profiles & Workflows

### Smart Profiles (`profiles/*.json`)
Activate any profile via `python engram_cli.py profile <name>` or `python install.py --profile <name>`:
- `all` — All 40 official skills active
- `minimal-core` — Lean 7-skill core (`debugger-rootcause`, `qa-code-reviewer`, `security-auditor`, `testing-strategy`, `refactoring-clean-code`, `memory-curator`, `git-release-engineering`)
- `fullstack-web` — Web UI, backend APIs, DB migrations, SEO, a11y, i18n, and performance
- `systems-cpp-rust` — Rust, C++20/23, embedded/IoT, performance, and security
- `ai-ml-python` — Python systems, PyTorch/ML engineering, LLM/RAG agents, and ETL pipelines
- `cloud-go-devops` — Go concurrency, Linux/networking, Docker/CI, observability/SRE, and architecture ADRs
- `mobile-desktop` — Cross-platform mobile (RN/Flutter), desktop (Tauri/Qt/Electron), UI craft, and a11y
- `game-dev-graphics` — Game loops, ECS, Vulkan/DX12/WebGPU, C++, Rust, and performance
- `security-audit` — Security auditing, debugging, QA review, cloud hardening, and release engineering

### Skills (`skills/*/SKILL.md` — 40 Official Skills)
| Domain | Skills |
| :--- | :--- |
| **Web & UI Craft** | `frontend-craft`, `ui-motion-microinteractions`, `humanizer-copy`, `seo-growth`, `accessibility-a11y`, `i18n-localization` |
| **Backend, Data & APIs** | `backend-architect`, `fullstack-integrator`, `database-migrations`, `sql-database-architect`, `api-docs-openapi`, `data-engineering-etl` |
| **Language & Runtime Specialists** | `python-systems-craft`, `typescript-node-craft`, `rust-systems-craft`, `cpp-modern-systems`, `go-concurrency-craft`, `csharp-dotnet-craft`, `php-modern-backend` |
| **Mobile, Desktop, AI & Graphics** | `mobile-crossplatform`, `desktop-app-craft`, `ai-ml-engineering`, `llm-rag-agent-builder`, `game-dev-graphics`, `embedded-iot-basics` |
| **Infra, SRE, Architecture & Docs** | `devops-infra`, `cloud-linux-networking`, `observability-sre`, `software-architecture-adr`, `git-release-engineering`, `tech-writing-docs` |
| **Quality, Security & Memory** | `security-auditor`, `debugger-rootcause`, `qa-code-reviewer`, `testing-strategy`, `performance-optimizer`, `refactoring-clean-code`, `memory-curator` |

### CLI Tools (`tools/` — 17 Stdlib Utilities & Auditors) & MCP Server (`memory/`)
All auditors share `tools/audit_schema.py` and support `--format json|markdown|sarif` plus `--fail-on critical|high|medium`.

| Component | Command | Purpose |
| :--- | :--- | :--- |
| `engram_cli.py` | `python engram_cli.py <cmd>` | Unified CLI (`scan`, `audit`, `recommend`, `profile`, `brain`, `hub`, `hook`, `export-ide`, `doctor`, `update`) |
| `agent-brain` MCP | `python memory/mcp_server.py` | 13 MCP tools (8 memory CRUD/search/graph + `recommend_stack`, `run_auditor`, `list_skills`, `get_skill_routing`, `get_audit_history`) |
| `audit_runner.py` | `python tools/audit_runner.py . --full` | Multi-language audit orchestrator combining built-in auditors + optional local linters (`ruff`, `mypy`, `tsc`, `eslint`, `cargo clippy`, `go vet`, etc.) |
| `secret_scanner.py` | `python tools/secret_scanner.py .` | Redacted secret, private key, JWT, DB URI & high-entropy scanner |
| `security_code_auditor.py` | `python tools/security_code_auditor.py .` | Multi-language SAST (Python, JS/TS, PHP, Go, Rust, C/C++, C#) for SQLi, command injection, deserialization, weak crypto, XSS, unsafe C/Rust |
| `dependency_auditor.py` | `python tools/dependency_auditor.py .` | Unpinned/wildcard & duplicate dependency checks across 8 ecosystems (offline-first, optional `--online`) |
| `code_quality_auditor.py` | `python tools/code_quality_auditor.py .` | Long functions/files, deep nesting, complexity, empty catches, debug prints & duplication |
| `sql_schema_auditor.py` | `python tools/sql_schema_auditor.py .` | Destructive DDL/DML without guards, `SELECT *`, FK index candidates & dynamic SQL checks |
| `api_contract_auditor.py` | `python tools/api_contract_auditor.py .` | OpenAPI/Swagger schema, auth, error catalog & REST naming checks |
| `architecture_dep_auditor.py` | `python tools/architecture_dep_auditor.py .` | Circular imports, god-module coupling & optional `.engram-rules.json` layer checks |
| `seo_a11y_auditor.py` | `python tools/seo_a11y_auditor.py .` | Heading hierarchy, alt/ARIA/labels, `<html lang>`, meta, canonical, OpenGraph, JSON-LD & CLS |
| `docker_infra_auditor.py` | `python tools/docker_infra_auditor.py .` | Dockerfile, Compose, GitHub Actions & Nginx security checks (root, `:latest`, unpinned actions, secrets) |
| `license_compliance_auditor.py` | `python tools/license_compliance_auditor.py .` | Project `LICENSE` & dependency license policy verification |
| `skill_token_auditor.py` | `python tools/skill_token_auditor.py .` | Validates all `SKILL.md` frontmatter, token budgets, `references/` links & routing collisions |
| `stack_recommender.py` | `python tools/stack_recommender.py .` | Detects stack -> recommends best profile, skill subset, auditors & matching `brain.db` memories |
| `frontend_auditor.py` | `python tools/frontend_auditor.py ./src` | Anti-AI-slop visuals/copy, a11y, SEO & `transition-all` static auditor |
| `project_scanner.py` | `python tools/project_scanner.py . --json` | Token-frugal stack, dependency, entrypoint & directory tree summary |
| `pattern_extractor.py` | `python tools/pattern_extractor.py <file> --save` | Redacts secrets, extracts symbols, formats for `agent-brain` |
| `context_packer.py` | `python tools/context_packer.py --task "..."` | Bundles auto-routed skills + recalled memories for subagents |
| `git_hooks.py` / `ide_exporter.py` | `python engram_cli.py hook` / `export-ide` | Installs pre-commit security hooks and exports active profile rules to Cursor, Claude Code & `AGENTS.md` |

### Slash Workflows (`workflows/` — 11 Multi-Agent Workflows)
- `/build-project` — Greenfield pipeline (scan -> recall -> contract freeze -> backend/frontend/SEO -> security & QA)
- `/save-to-brain` — Extract, sanitize, link, and persist reusable project patterns
- `/reuse-from-brain` — Recall patterns from another project and adapt to the current stack
- `/polish-frontend` — Run `frontend_auditor.py` + ordered visual redline passes
- `/deep-review` — Multi-lens pre-release security, correctness, performance, and UI audit
- `/full-audit` — Run `audit_runner.py --full` across all detected languages and produce prioritized remediation
- `/init-project-brain` — Scan repo, recommend profile/skills, recall past memories, and seed baseline architecture memory
- `/migrate-refactor` — Measure tests & complexity first, apply incremental behavior-preserving refactors, and compare deltas
- `/debug-incident` — Hypothesis-driven log/trace root cause analysis -> regression test -> `brain.db` bugfix record
- `/prepare-release` — Tests + security/secret/license audit + changelog + version verification gate
- `/create-skill-and-tool` — Author new skill/tool -> validate with `skill_token_auditor.py` & `security_scanner.py` -> prepare Store entry

---

## Security Model

- **Loopback-Only Binding:** `hub.py` binds exclusively to `127.0.0.1` and never listens on `0.0.0.0`.
- **Anti-CSRF & Anti-DNS-Rebinding:** FastAPI middleware enforces strict `Host` and `Origin` allowlists plus a per-session cryptographic `X-Hub-Token` (constant-time `hmac.compare_digest`), injected into same-origin HTML via `<meta name="hub-token">`.
- **Mandatory Pre-Install Scanning:** External GitHub URLs and `.zip` uploads are staged in a temporary directory and scanned by `hub/backend/security_scanner.py` (prompt injection, invisible Unicode, secret exfiltration, Python AST inspection, zip-slip protection) before installation.
- **Data Safety:** `install.py` and `update.py` never delete `brain.db`, never overwrite other MCP servers in `mcp_config.json`, and manage only the `<!-- AISKILLSET:START --> ... <!-- AISKILLSET:END -->` block in `GEMINI.md`.

See [SECURITY.md](./SECURITY.md) for the full threat model and reporting instructions.

---

## Contributing & Publishing Skills to the Store

1. Use **Settings -> Store PR Packager** inside `python hub.py` to validate a skill or tool and generate its `registry/catalog.json` entry.
2. Fork this repository, add your files, append the entry to `registry/catalog.json`, and open a Pull Request.
3. GitHub Actions (`.github/workflows/validate-registry.yml` and `tests.yml`) automatically verify schema compliance, permissive license allowlist, static security scan, Python tests, and frontend build.

Read [CONTRIBUTING.md](./CONTRIBUTING.md) for full guidelines.

---

## License & Attribution

- Licensed under the **MIT License** — see [LICENSE](./LICENSE).
- Synthesized patterns and open-source attributions are documented in [THIRD_PARTY_LICENSES.md](./THIRD_PARTY_LICENSES.md).

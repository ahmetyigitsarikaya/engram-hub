# engram-hub

Local-first hub for **AI agent skills (`SKILL.md`)**, **persistent SQLite FTS5 memory (Model Context Protocol / MCP)**, **multi-agent workflow orchestration**, and **zero-git GitHub installs** — built for [Antigravity](https://github.com/ahmetyigitsarikaya/engram-hub) with pre-install static security scanning.

[![Version](https://img.shields.io/badge/version-v1.0.0-111317?style=flat-square&labelColor=08090B)](https://github.com/ahmetyigitsarikaya/engram-hub/releases/tag/v1.0.0)
[![License: MIT](https://img.shields.io/badge/license-MIT-22C55E?style=flat-square&labelColor=08090B)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-38BDF8?style=flat-square&labelColor=08090B)](./requirements.txt)
[![MCP 2025-03-26](https://img.shields.io/badge/MCP-2025--03--26%20stdio-F4F5F7?style=flat-square&labelColor=08090B)](./memory/mcp_server.py)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-38BDF8?style=flat-square&labelColor=08090B)](./CONTRIBUTING.md)

---

## What is engram-hub?

`engram-hub` is a local-first developer workbench and reusable engineering ecosystem for AI coding agents. Instead of repeating architecture rules, UI design standards, or cross-project lessons in every chat session, `engram-hub` packages them into a single, versioned local workspace:

- **Persistent Cross-Project Brain (MCP + CLI):** Zero-dependency Python **SQLite + FTS5 (BM25)** memory store with Turkish/English diacritic normalization, partial-token matching, smart deduplication, cross-project recall (`recall_project`), and a lightweight `memory_links` knowledge graph (`depends_on`, `pairs_with`, `evolved_from`).
- **Modular `SKILL.md` Library (16 Skills):** Progressive-disclosure engineering skills with dedicated `references/` and `templates/`, including anti-AI-slop frontend craft (`frontend-craft`, `ui-motion-microinteractions`, `humanizer-copy`), backend architecture, OWASP security auditing, systematic debugging, and QA verification gates.
- **Local Web Hub & MCP Playground (`python hub.py`):** Pre-built React + TypeScript + Tailwind UI served by FastAPI on `127.0.0.1` — **no Node.js or `git` required at runtime**. Includes a live stdio MCP Playground, interactive SVG `memory_links` graph, `SKILL.md` split editor, and `Ctrl+K` command palette.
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
    Skills["skills/* (16 SKILL.md)\nworkflows/* (5 Slash Flows)"]
    MCP["memory/mcp_server.py\n(Stdio JSON-RPC 2.0)"]
    Brain[("~/.agent-brain/brain.db\nSQLite + FTS5 + memory_links")]
    Hub["hub.py -> FastAPI (127.0.0.1)\n+ Pre-built React/Vite UI"]
    Gate["hub/backend/security_scanner.py\n+ github_engine.py (Zero-Git)"]
    Reg["registry/catalog.json\n(35 Packages + 4 Bundles)"]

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

### Option A — Clone with Git
```bash
git clone https://github.com/ahmetyigitsarikaya/engram-hub.git
cd engram-hub
```

### Option B — Zero-Git (Download Release ZIP)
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

---

## Repository Structure

```text
engram-hub/
├── AGENTS.md                       # Token-frugal global rules & Skill Routing Table
├── VERSION                         # Semantic version (1.0.0)
├── installer_core.py               # Pure-Python install, update, doctor & uninstall engine
├── install.py / update.py          # Interactive installer & one-command updater
├── hub.py                          # Local-only Hub launcher (127.0.0.1)
├── config/hub_config.json          # GitHub repo, branch & extra registry URLs
├── orchestrator/
│   ├── MASTER_ORCHESTRATOR.md      # Two-Plane (Plan -> Execute -> Verify) protocol
│   └── SUBAGENT_PROTOCOL.md        # Handoff envelopes, API contracts & QA gates
├── memory/
│   ├── brain_store.py              # SQLite + FTS5 (BM25) + TR/EN norm + memory_links
│   ├── memory_cli.py               # Single-line CLI (--json & human output)
│   └── mcp_server.py               # Standalone stdio JSON-RPC 2.0 MCP server
├── hub/
│   ├── backend/                    # FastAPI API, Zero-Git GitHub engine & Security Scanner
│   └── frontend/                   # React + TypeScript + Tailwind UI (pre-built dist/)
├── registry/
│   ├── catalog.json                # 35 official & verified community packages + 4 bundles
│   └── schema.json                 # Strict JSON Schema validated in CI
├── skills/                         # 16 modular skills (SKILL.md + references/ + templates/)
├── tools/                          # 4 Python stdlib CLI utilities
├── workflows/                      # 5 multi-agent slash workflows
├── tests/                          # Unit, CLI, MCP stdio, installer, security & Hub API tests
└── .github/workflows/              # Automated registry validation & test CI
```

---

## Included Skills, Tools & Workflows

### Skills (`skills/*/SKILL.md`)
| Skill | Focus |
| :--- | :--- |
| `frontend-craft` | Anti-AI-slop UI craft, product direction contract, semantic neutral + single-accent tokens, 4px/8px grid, WCAG AA |
| `ui-motion-microinteractions` | GPU-composited transitions (`transform`/`opacity`), <=260ms budgets, `prefers-reduced-motion` |
| `humanizer-copy` | Plain, specific, reader-first EN/TR UI microcopy, empty states, error messages, and docs |
| `backend-architect` | Layered API architecture, typed DTOs, RFC-style error envelopes, object-level auth, caching |
| `fullstack-integrator` | End-to-end Frontend–Backend contract alignment, typed clients, env & CORS/cookie hygiene |
| `database-migrations` | Zero-downtime expand-and-contract migrations, lock-safe indexing, N+1 elimination |
| `seo-growth` | Semantic HTML5, JSON-LD structured data, OpenGraph/Twitter cards, Core Web Vitals |
| `security-auditor` | Trust-boundary OWASP Top 10 reviews (BOLA/IDOR, SQLi/XSS/SSRF, CORS/CSRF, secret hygiene) |
| `devops-infra` | Multi-stage non-root Dockerfiles, CI/CD ordering, Nginx/Caddy reverse proxies, rollbacks |
| `debugger-rootcause` | Four-phase hypothesis-driven root-cause investigation and red-green regression tests |
| `qa-code-reviewer` | Two-stage pre-delivery gate enforcing fresh command verification evidence |
| `testing-strategy` | Testing Trophy architecture, hermetic AAA fixtures, boundary tests, zero sleep flakiness |
| `performance-optimizer` | Measure-first bundle, React render, query latency, and memory-leak engineering |
| `api-docs-openapi` | Contract-first OpenAPI 3.1 specs with deterministic `operationId`s and error catalogs |
| `refactoring-clean-code` | Behavior-preserving incremental refactoring backed by characterization tests |
| `memory-curator` | Sanitizing, categorizing, linking, and recalling cross-project patterns in `agent-brain` |

### CLI Tools (`tools/`) & MCP Server (`memory/`)
| Component | Command | Purpose |
| :--- | :--- | :--- |
| `agent-brain` MCP | `python memory/mcp_server.py` | 8 MCP tools (`save_memory`, `search_memory`, `get_memory`, `list_memories`, `recall_project`, `link_memories`, `update_memory`, `delete_memory`) |
| `memory_cli.py` | `python memory/memory_cli.py search "query" --json` | Single-line terminal interface + JSON `export`/`import` |
| `project_scanner.py` | `python tools/project_scanner.py . --json` | Token-frugal stack, dependency, entrypoint & directory tree summary |
| `pattern_extractor.py` | `python tools/pattern_extractor.py <file> --save` | Redacts secrets, extracts symbols, formats for `agent-brain` |
| `frontend_auditor.py` | `python tools/frontend_auditor.py ./src --fail-on-critical` | Static auditor for AI-slop visuals/copy, a11y, SEO & `transition-all` |
| `context_packer.py` | `python tools/context_packer.py --task "..."` | Bundles auto-routed skills + recalled memories for subagents |

### Slash Workflows (`workflows/`)
- `/build-project` — Greenfield pipeline (scan -> recall -> contract freeze -> backend/frontend/SEO -> security & QA)
- `/save-to-brain` — Extract, sanitize, link, and persist reusable project patterns
- `/reuse-from-brain` — Recall patterns from another project and adapt to the current stack
- `/polish-frontend` — Run `frontend_auditor.py` + ordered visual redline passes
- `/deep-review` — Multi-lens pre-release security, correctness, performance, and UI audit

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

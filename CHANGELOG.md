# Changelog

All notable changes to `engram-hub` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-17

### Added
- **Orchestration & Global Rules:** `AGENTS.md`, `orchestrator/MASTER_ORCHESTRATOR.md`, and `orchestrator/SUBAGENT_PROTOCOL.md` defining two-plane orchestration, handoff envelopes, API contracts, and verification gates.
- **Persistent Brain Engine (`memory/`):** Zero-dependency SQLite + FTS5 (BM25) storage with Turkish/English diacritic normalization, smart upsert deduplication, `memory_links` knowledge graph, `memory_cli.py`, and standalone stdio JSON-RPC 2.0 `mcp_server.py` (`2025-03-26`).
- **16 Modular Skills (`skills/`):** Progressive-disclosure `SKILL.md` library with `references/` and `templates/` covering anti-AI-slop frontend craft, motion, humanizer copy, backend architecture, full-stack integration, zero-downtime migrations, SEO, OWASP security, DevOps, root-cause debugging, QA review, testing, performance, OpenAPI 3.1, refactoring, and memory curation.
- **4 Agent CLI Tools (`tools/`) & 5 Slash Workflows (`workflows/`):** `project_scanner.py`, `pattern_extractor.py`, `frontend_auditor.py`, `context_packer.py`, plus `/build-project`, `/save-to-brain`, `/reuse-from-brain`, `/polish-frontend`, and `/deep-review`.
- **Pure-Python Antigravity Installer & Updater:** `installer_core.py`, interactive `install.py` (+ `--yes`, `--doctor`, `--uninstall`), and `update.py` (+ `--github`, `--dry-run`, `--check`, `--git-pull`) with BOM-free UTF-8 JSON merging, timestamped `.bak` backups, and marked `GEMINI.md` blocks.
- **Local Visual Hub & Zero-Git Store (`hub/`, `hub.py`, `registry/`):**
  - Loopback-only (`127.0.0.1`) FastAPI backend with `Host`/`Origin` allowlists and per-session `X-Hub-Token`.
  - Pre-built React + TypeScript + Tailwind frontend (`hub/frontend/dist/`) requiring no Node.js at runtime.
  - Zero-Git GitHub engine (`hub/backend/github_engine.py`) with ETag caching, subfolder extraction, zip-slip protection, and automatic rollback self-updates.
  - Pre-install static security scanner (`hub/backend/security_scanner.py`) for prompt injection, hidden Unicode, secret exfiltration, and Python AST inspection.
  - Store catalog (`registry/catalog.json` + `schema.json`) with 35 official & verified community packages and 4 bundles.
- **CI & Automated Tests:** GitHub Actions workflows (`.github/workflows/tests.yml`, `validate-registry.yml`) and 22 unit/integration tests under `tests/`.

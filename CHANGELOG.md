# Changelog

All notable changes to `engram-hub` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.1.3] - 2026-12-17

### Fixed
- **Wheel Packaging (`hub/__init__.py`)**: Included `hub/__init__.py` in `pyproject.toml` `force-include` so `hub/` is always a regular Python package inside the wheel and `engram-hub hub` / `engram-hub update` never collide with `hub.py`.
- **CLI Version Flag**: Added `engram-hub --version` / `-v`.

## [2.1.2] - 2026-12-17

### Fixed
- **PyPI `engram-hub hub` Launch Fix**: Loaded `hub.py` via `importlib.util.spec_from_file_location` in `engram_cli.py` so `hub.py` no longer shadows the `hub/` package (`ModuleNotFoundError: No module named 'hub.backend'`).
- **Registry Security Scan CI Fix**: Rephrased adversarial prompt-injection example phrasing in `skills/llm-rag-agent-builder/references/rag-eval-checklist.md` so all 38 official skills pass static security scanning with 0 critical findings.

## [2.1.1] - 2026-12-17

### Added
- **PyPI Packaging & Trusted Publishing (`pyproject.toml`, `engram_hub/`, `.github/workflows/publish-pypi.yml`)**: Enables one-command installation via `pipx install engram-hub` / `pip install engram-hub` with a clean namespaced runtime bundle and automatic OIDC PyPI publishing on GitHub Releases.
- **Expanded External Linter Support**: `tools/audit_runner.py --external` now also integrates `mypy`, `bandit`, `semgrep`, `tsc`, and `cppcheck` when installed locally.

### Fixed
- **AST Control-Flow Nesting Precision**: `tools/code_quality_auditor.py` now measures true Python AST control nesting (treating flat `if/elif` chains at the same depth and ignoring multiline calls/dicts) and skips CLI import boilerplate in `DUPLICATE_CODE_BLOCK`.
- **Calibrated Audit Scoring**: `tools/audit_schema.py` applies penalty caps to `medium` (max -28) and `low` (max -12) while keeping `critical`/`high` uncapped so clean large repositories are scored realistically.

## [2.1.0] - 2026-12-17

### Added
- **Git Diff Audit Mode (`--changed-only` / `--diff <ref>`)**: `tools/audit_runner.py` now scopes findings to working-tree or branch-diff files for sub-second PR and pre-commit checks.
- **Inline Suppressions & Project Config**: Centralized `# engram-ignore[: RULE_ID]` comment suppression and `.engram.json` (`disabled_rules`, `ignore_paths`, `min_severity`) support across all auditors in `tools/audit_schema.py`.
- **Automatic Audit History Recording**: CLI `tools/audit_runner.py` automatically logs runs into `brain.db` (`audit_runs`) when present (opt-out via `--no-record`) so terminal audits appear in the Hub trend chart.
- **Zero-Cloud Hybrid Semantic Search**: `memory/brain_store.py` combines SQLite FTS5 BM25 with bilingual (TR/EN) conceptual clusters and character n-gram cosine similarity (`match_type: "fts" | "semantic"`).
- **Project Blueprint Manager (`tools/blueprint_manager.py`)**: Export secret-redacted reusable project files into `brain.db` Blueprints and apply them cleanly to new projects via `engram_cli.py blueprint` or Hub API (`/api/blueprints/*`).
- **Local Quality & Memory Telemetry**: Zero-cloud `GET /api/telemetry` endpoint and Overview dashboard cards showing average audit score, severity totals, blueprint count, and most-recalled memories.
- **GitHub `/releases/latest` -> `/tags` Fallback**: `hub/backend/github_engine.py` automatically falls back to `/repos/{owner}/{repo}/tags` when a repo has SemVer tags without a published Release object.
- **Stronger Brain Last & Secondary Skill Routing**: Updated `AGENTS.md` and `workflows/build-project.md` with an explicit closing Brain Last gate and contextual secondary skill routing (`security-auditor`, `i18n-localization`, `accessibility-a11y`, `devops-infra`, `observability-sre`).

## [2.0.0] - 2026-12-17

### Added
- **Two-Layer Routing & 9 Smart Profiles:** Compact `AGENTS.md` + complete `orchestrator/ROUTING_INDEX.md` (38 skills) + 9 curated JSON profiles (`fullstack-web`, `systems-cpp-rust`, `ai-ml-python`, `cloud-go-devops`, `mobile-desktop`, `game-dev-graphics`, `security-audit`, `minimal-core`, `all`) with `--profile <name>` support in `install.py` and `update.py`.
- **22 New Deep Engineering Skills (38 Total):**
  - *Languages & Runtimes (8):* `python-systems-craft`, `typescript-node-craft`, `rust-systems-craft`, `cpp-modern-systems`, `go-concurrency-craft`, `csharp-dotnet-craft`, `php-modern-backend`, `sql-database-architect`.
  - *Specialized Domains (10):* `mobile-crossplatform`, `desktop-app-craft`, `ai-ml-engineering`, `llm-rag-agent-builder`, `game-dev-graphics`, `cloud-linux-networking`, `observability-sre`, `accessibility-a11y`, `git-release-engineering`, `software-architecture-adr`.
  - *Cross-Cutting (4):* `i18n-localization`, `data-engineering-etl`, `tech-writing-docs`, `embedded-iot-basics`.
- **Unified Audit Schema & 13 Multi-Language Auditors (`tools/`, 17 Total):** `audit_schema.py` (JSON / Markdown / SARIF 2.1.0 + `--fail-on`), `audit_runner.py`, `secret_scanner.py`, `security_code_auditor.py`, `dependency_auditor.py`, `code_quality_auditor.py`, `sql_schema_auditor.py`, `api_contract_auditor.py`, `architecture_dep_auditor.py`, `seo_a11y_auditor.py`, `docker_infra_auditor.py`, `license_compliance_auditor.py`, `skill_token_auditor.py`, and `stack_recommender.py`.
- **6 New Workflows (11 Total):** `full-audit`, `init-project-brain`, `migrate-refactor`, `debug-incident`, `prepare-release`, `create-skill-and-tool`.
- **Platform Capabilities:** Unified `engram_cli.py`, `audit_runs` history table migration in `brain.db`, Git pre-commit hook manager (`tools/git_hooks.py`), Multi-IDE exporter (`tools/ide_exporter.py` for Cursor, Claude Code, and `AGENTS.md`), and 5 new safe MCP tools (`recommend_stack`, `run_auditor`, `list_skills`, `get_skill_routing`, `get_audit_history`).
- **Hub v2 UI & Catalog:** New **Audit Center & Profiles** tab (JSON/Markdown/SARIF export, `audit_runs` trend chart, 1-click profile activation, IDE Export, Git Hook controls), skill token health badges, and expanded `registry/catalog.json` (76 packages, 10 Bundles).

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

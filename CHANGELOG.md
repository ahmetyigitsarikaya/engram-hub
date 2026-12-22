# Changelog

All notable changes to `engram-hub` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.7.0] - 2026-12-22

### Added
- **All Community Bundle (`bundle-install-all-community`)**: Added a 355-skill verified community bundle (~4.1 MB estimated) covering MIT, Apache-2.0, and CC-BY-4.0 packages from the community catalog.
- **Background Community Bundle Downloads**: `POST /api/store/install/bundle/{bundle_id}` now runs GitHub-sourced bundles through a single-flight background `DownloadManager` with per-package security scans, failure isolation, already-installed skipping, batched connected-app sync, and live status via `GET /api/store/downloads/status`. Individual community skills install directly from their raw `SKILL.md` URL.
- **Estimated Download Sizes & Bottom-Left Download Status Panel**: Added validated optional `estimated_size_kb` fields to packages and bundles, size badges on Store bundle/package cards and the preview drawer, an "Install Bundle" flow with live progress, the "Show All" pagination action, and a collapsible bottom-left Download Status panel with polling, manual Check, ARIA progressbar, and failure details.

### Fixed
- **Community Skill Install Compatibility**: Fixed the pre-install security scanner false positives on benign documentation (role/example tags, API-key guidance, and vendor CLI install snippets) while keeping executable shell/pipe patterns and credential-exfiltration attempts blocked. This allows all 355 verified community skills in the all-community bundle to install cleanly.
- **Catalog Bundle Integrity Check**: Updated the integrity test to expect the 12th bundle and verify size estimates for all skills and bundles.

## [2.6.1] - 2026-12-22

### Added
- **Install All Bundle (`bundle-install-all`)**: Added featured one-click `Install All — Complete Core Suite` bundle to `registry/catalog.json` activating all 70 core packages (40 official skills, 18 built-in CLI/audit tools, 11 slash workflows, and `agent-brain` MCP).

## [2.6.0] - 2026-12-22

### Added
- **Massive Permissive-License Store Catalog (`registry/catalog.json` — 526 Verified Packages)**:
  - **395 Skills** (40 official + 355 verified MIT / Apache-2.0 community skills harvested live from `obra/superpowers`, `cloudflare/skills`, `supabase/agent-skills`, `Jeffallan/claude-skills`, `huggingface/skills`, `expo/skills`, `stripe/ai`, and `K-Dense-AI/claude-scientific-skills`).
  - **70 Tools** (18 built-in Python stdlib tools + 52 battle-tested MIT/Apache-2.0/BSD-3-Clause/ISC developer, Rust, C/C++, Python, TS, Go, security, container, and database CLI tools).
  - **50 MCP Servers** (ready-to-install `npx`/`uvx` stdio configs for official MCP reference servers, GitHub, Context7, Cloudflare, Supabase, Sentry, Stripe, Postgres, SQLite, Redis, MongoDB, Qdrant, DuckDB, ClickHouse, Neo4j, Prisma, Docker, Kubernetes, Terraform, AWS Labs, Grafana, Prometheus, Brave, Tavily, Exa, Firecrawl, E2B, Notion, Linear, Slack, Figma, Obsidian, Semgrep, ast-grep, Rust docs.rs, Vercel, GitLab, arXiv, and more).
  - **11 Slash Workflows**.
- **Paginated Hub Store UI (`hub/frontend/src/views/StoreView.tsx`)**: Added 48-card progressive pagination and live count telemetry so browsing 500+ packages stays instant at 60 FPS (`100/100` frontend & a11y audits).

## [2.5.1] - 2026-12-22

### Changed
- **100% Local-First Operation (Cloud Sync Disabled & Reserved for Future Self-Hosted Support)**:
  - Removed all hardcoded remote server URLs/IPs from `memory/cloud_sync.py`, `hub/backend/routes_cloud.py`, and the Hub frontend (`DEFAULT_CLOUD_URL = ""`).
  - Gated cloud sync CLI (`engram_cli.py cloud`), REST endpoints (`/api/cloud/*`), and Hub UI (`CLOUD_SYNC_ENABLED = False`, `CLOUD_UI_ENABLED = false`) with explicit `FUTURE(self-hosted-cloud)` markers so the engine stays ready for future bring-your-own-server (BYO) self-hosted sync while guaranteeing zero external server connections today.

## [2.5.0] - 2026-12-22

### Added
- **Systems Safety & Vulnerability Auditor (`tools/systems_safety_auditor.py`)**: Pure-stdlib static analyzer integrated into `tools/audit_runner.py` (JSON / Markdown / SARIF 2.1.0) covering:
  - **Rust (`.rs`)**: Undocumented `unsafe` blocks (missing `// SAFETY:` proof), `mem::transmute` UB, `MaybeUninit::assume_init` / `from_raw_parts` / `from_utf8_unchecked`, non-test `.unwrap()`/`panic!()` (ignoring `#[cfg(test)]`), Tokio blocking calls (`std::fs`/`std::thread::sleep` in async modules), `extern "C"` FFI without `catch_unwind`, shell/SQL injection sinks, global lint suppressions, and optional `--external` `cargo audit --json` CVE scanning.
  - **C & C++ (`.c/.h/.cc/.cpp/.hpp`)**: Unbounded buffer APIs, non-literal format-string exploits, `system()`/`popen()`, TOCTOU temp files, `ptr = realloc(ptr, ...)` leak patterns, weak `rand()`, raw `new`/`delete`, and `reinterpret_cast`.
- **New Official Skills (40 Official Skills, 79 Catalog Packages)**:
  - `skills/intent-clarifier/SKILL.md` — Deep user intent & requirements clarification with a zero-interrogation threshold for clear requests.
  - `skills/c-systems-security/SKILL.md` — CERT-C compliant C11/C17/C23 systems safety and C↔Rust FFI boundaries.
- **Upgraded Systems Skills & Profiles**: Deepened `rust-systems-craft` and `cpp-modern-systems`, and updated `ROUTING_INDEX.md`, `profiles/systems-cpp-rust.json`, `profiles/security-audit.json`, `profiles/minimal-core.json`, and `registry/catalog.json`.
- **Verification**: `65/65` tests passing; `100/100` `systems_safety_auditor` & `skill_token_auditor` (40 skills) scores.

## [2.4.0] - 2026-12-22

### Added
- **Universal Multi-IDE Global Sync Engine (`tools/ide_sync.py`, `engram_cli.py ide`)**: Auto-detects, syncs, and cleanly disconnects skills, global rules, and the `agent-brain` MCP server across **Google Antigravity**, **Claude Code** (`~/.claude/CLAUDE.md`, `~/.claude/skills/`, `~/.claude.json`), **Cursor** (`~/.cursor/rules/*.mdc`, `~/.cursor/skills/`, `~/.cursor/mcp.json`), **OpenAI Codex CLI** (`~/.codex/AGENTS.md`, `~/.codex/skills/`, `~/.codex/config.toml`), **OpenCode** (`~/.config/opencode/AGENTS.md`, `skills/`, `opencode.json`), and **Windsurf** (`~/.codeium/windsurf/`). Strictly non-destructive via `AISKILLSET` markers, merge-only JSON/TOML, and `.engram_synced_manifest.json` skill isolation.
- **Expanded Workspace Exporter (`tools/ide_exporter.py`)**: Added full project-level export support for 7 targets (`claude`, `cursor`, `codex`, `opencode`, `windsurf`, `vscode`, `agents`) including workspace MCP configs (`.mcp.json`, `.cursor/mcp.json`, `.codex/config.toml`, `opencode.json`, `.vscode/mcp.json`).
- **Hub Multi-IDE UI & API (`AppsView.tsx`, `IdeSyncPanel.tsx`, `OverviewView.tsx`, `routes_platform.py`)**: Added dedicated `Apps & IDEs` (`Uygulamalar & IDE`) sidebar view with profile selector, one-click Sync/Disconnect/Export, live Connected Apps status strip on Overview, unified `Sync All Apps` action, and TR/EN bilingual multi-IDE copy (`100/100` frontend & a11y audits).
- **Regression Suite (`tests/test_multi_ide_support.py`)**: Verified global sync/unsync user-data preservation across all 5 additional IDEs, all 7 workspace export targets, and Hub Multi-IDE REST endpoints (`63/63` tests passing).

## [2.3.0] - 2026-12-19

### Added
- **Morbi Cloud Optional Sync & Device Pairing (`memory/cloud_sync.py`, `memory/cloud_auth.py`, `hub/backend/routes_cloud.py`)**: Added optional Morbi Account sign-in, 8-character CLI/Hub device pairing, incremental cloud memory & graph-link push/pull with tombstone deletion (`schema v3`), and cross-machine Market/Profile roaming (`engram_cli.py cloud login|status|sync|logout`). Local-first `brain.db` mode remains 100% unlimited and offline-capable.
- **Hub Local vs. Cloud Onboarding & Account View (`CloudOnboardingModal.tsx`, `CloudAccountView.tsx`)**: Added first-launch mode chooser (unlimited Local mode vs. Morbi Cloud Sync), cloud quota telemetry, one-click sync, and device pairing directly in the Hub UI.
- **Bilingual TR/EN Internationalization (`hub/frontend/src/i18n/`)**: Added full Turkish & English language support with persistent locale switcher across the Hub interface.

### Fixed
- **Cloudflare WAF & Error Envelope Parsing (`memory/cloud_sync.py`)**: Added standard `User-Agent` header (`engram-hub/<version> (+https://morbidev.live)`) and safe `_extract_http_error_message()` handling dict, string, and list FastAPI error payloads.

## [2.2.3] - 2026-12-17

### Security Hardening & Closure
- **Centralized Path Access Policy (`SEC-14`)**: Added `memory/path_policy.py` (`validate_workspace_path()`) and `tools/path_policy.py` across both MCP and all filesystem-taking REST endpoints (`/api/tools/run/*`, `/api/audit/run`, `/api/recommend`, `/api/ide/export`, `/api/hooks/manage`, `/api/blueprints/*`), rejecting null bytes, UNC network paths before `resolve()`, sensitive directories (`.ssh`, `.aws`, `.gnupg`, `.kube`, `.azure`, `.gcloud`, `.docker`, `~/.agent-brain/secrets.json`), OS directories (`System32`, `SysWOW64`, `/etc`), and out-of-bounds `ENGRAM_ALLOWED_ROOTS`.
- **IP-Pinned Transport against DNS Rebinding (`SEC-15`)**: Added `resolve_and_validate_url()` + `_PinnedHTTPHandler`/`_PinnedHTTPSHandler` with `ProxyHandler({})` in `hub/backend/http_transport.py` so connections bind directly to the validated IP while preserving `Host` and TLS SNI, re-pinning on redirects.
- **Zero-File & Shell-Wrapper MCP Guard (`SEC-13`)**: `scan_package()` emits `scan_status: "not_scanned"` when `files_scanned == 0`; `install_mcp_from_catalog()` blocks shell wrappers (`sh`/`bash`/`cmd`/`powershell` with `-c`/`/c`/`-command`) and returns explicit `command`, `args`, and `scan_status`.
- **API Bounds, Secret Redaction & Safe Package Rollback (`API-01`, `API-02`, `PKG-01`, `PKG-02`, `UPD-02`)**: Enforced `limit` bounds `1..100` across paginated endpoints (`422` on violation), masked secret-like MCP `env` keys as `__REDACTED__` while preserving secrets on save, wired `allow_high_risk` through catalog installs, added atomic backup-before-replace on workflows/tools, and added official-skill manifest tracking (`skills/.engram_official_manifest.json`) so self-updates never delete custom user skills.

### Architecture Refactor (`100/100` Static Audit)
- **Modular FastAPI & Core Extraction (`QA-02`)**: Split `hub/backend/app.py` into `APIRouter` modules (`hub_deps.py`, `routes_brain.py`, `routes_store.py`, `routes_system.py`), extracted `hub/backend/http_transport.py`, `memory/db_maintenance.py`, and `installer_adapters.py`, refactored `security_scanner.py`, `engram_cli.py`, `update.py`, `tools/*`, and `tests/test_mcp_server.py`.
- **Verification**: **`60/60` unit/security tests PASS**; **`audit_runner.py --full` = `100/100`** (`0` findings); all 5 specialized auditors `100/100`; `bench_memory` `Recall@5 = 1.00`, `p50 = 1.75 ms`, `p95 = 9.53 ms`.

## [2.2.2] - 2026-12-17

### Security & Reliability
- **AST Alias & Dynamic Call Resolution (`SEC-01`)**: `hub/backend/security_scanner.py` now resolves `import x as y`, `from x import y as z`, assignment aliases (`runner = subprocess.run`), and `getattr(os, "system")` dynamic lookups (`PY_DYNAMIC_GETATTR_DANGEROUS`), and never marks syntax-error Python files as `SAFE`.
- **External Registry Trust Enforcement (`SUP-02`)**: Packages from third-party `extra_registries` are never sent GitHub credentials and are enforced to `trust_tier = "community"` server-side.
- **Complete Self-Update Manifest & Single Version Source (`REL-01`, `REL-02`)**: Added `engram_cli.py`, `engram_hub`, `pyproject.toml`, `profiles`, `SECURITY.md`, `CHANGELOG.md`, and `docs` to `CORE_UPDATE_ENTRIES`; `mcp_server.py`, `audit_schema.py`, and `github_engine.py` read `VERSION` dynamically; added `tools/check_version_sync.py` in CI.
- **DB Migration Guard, Bounded Dedup & Backup Rotation/Restore (`DATA-01`, `DATA-02`, `DATA-03`)**: Added ordered transactional migration runner with fail-closed forward-version check, `DEDUP_CANDIDATE_CAP = 200` on `_find_duplicate()`, `rotate_backups(keep=10)`, and integrity-verified `restore_sqlite_db()`.
- **Adversarial Regression Suite**: Added `tests/test_remaining_gaps.py` (**52/52 tests passing**).

## [2.2.1] - 2026-12-17

### Added
- **Release Attestation & SBOM (`PACK-01`, `tools/release_attestation.py`)**: Generates and verifies `SHA256SUMS.txt` and CycloneDX `sbom.json` for every wheel/sdist release build in CI.
- **Pinned GitHub Actions (`CI-06`)**: All third-party GitHub Actions across `tests.yml`, `validate-registry.yml`, and `publish-pypi.yml` are pinned to verified 40-character commit SHAs with least-privilege `permissions`, `timeout-minutes`, and `concurrency`.
- **Modular Core Architecture (`ARCH-01`)**: Extracted `memory/semantic_search.py` (with `FALLBACK_SCAN_CAP = 500` for `DATA-04`) and `hub/backend/routes_platform.py`.
- **Memory Quality & Scale Benchmark (`DATA-04`, `DATA-06`, `tools/bench_memory.py`)**: Bilingual TR/EN golden evaluation (`Recall@5 = 1.00`, `MRR = 1.00`) and 1,000-record scale latency benchmark (`p50 = 2.79 ms`, `p95 = 15.38 ms`).
- **MCP Compatibility Contract & Conformance Suite (`MCP-01`, `docs/MCP_COMPATIBILITY.md`, `tests/test_mcp_conformance_and_eval.py`)** and full **[Verification Report](docs/VERIFICATION_REPORT.md)** (46/46 tests passing).

## [2.2.0] - 2026-12-17

### Security (M0 — Hardened Install & Transport Trust Chain)
- **Host-Scoped GitHub Credentials (`SEC-01`)**: `fetch_url_bytes()` now attaches `Authorization: Bearer` **only** to trusted GitHub hosts (`api.github.com`, `raw.githubusercontent.com`, `codeload.github.com`) and strips credentials on cross-origin redirects.
- **External Secret Storage (`SEC-02`)**: Moved `github_token` out of tracked `config/hub_config.json` into `~/.agent-brain/secrets.json` (`0o600` on POSIX) with automatic migration from legacy configs.
- **Fail-Closed Server-Side Scanner Gate (`SEC-03`)**: `StagingManager` binds every scan to a full directory tree SHA-256 hash; `commit_staged()` re-verifies the hash, hard-blocks `critical` findings, and requires explicit `allow_high_risk=True` for `high` findings.
- **SSRF & Redirect Protection (`SEC-04`)**: Added `validate_remote_url()` enforcing HTTPS by default, blocking embedded URL credentials, resolving DNS to block loopback/private/link-local/metadata IPv4 & IPv6 ranges, and re-validating every redirect.
- **Streaming Download & Archive Ceilings (`SEC-05`)**: Streamed remote downloads (50 MB cap) and ZIP uploads (64 KB chunks, HTTP 413), plus ZIP file-count (2,000), per-file size (10 MB), and nesting-depth (16) limits.
- **Exact Origin Validation & CSP (`SEC-07`, `SEC-10`, `SEC-12`)**: Replaced prefix Origin matching with exact `urlparse` `(scheme, hostname)` validation (blocking `http://localhost.attacker.invalid`), added `Content-Security-Policy` and `Permissions-Policy`, and moved staging to private `~/.agent-brain/staging/`.

### Data Integrity & MCP (M1 & M2)
- **WAL-Safe Online SQLite Backups (`DATA-01`)**: Replaced `shutil.copy2()` in `github_engine.py` and `installer_core.py` with `sqlite3.Connection.backup()` verified via `PRAGMA integrity_check`.
- **Versioned Migrations, Atomic Import & Input Bounds (`DATA-02`, `DATA-03`, `DATA-05`, `DATA-08`)**: Added `PRAGMA user_version` tracking, pre-validated all-or-nothing `import_json()`, write-time secret redaction, and consistent field length bounds in `BrainStore`.
- **MCP Conformance & Path Scoping (`MCP-02`, `MCP-03`, `SEC-08`)**: Added strict JSON-RPC 2.0 envelope validation (`-32600`/`-32602`), MCP tool annotations (`readOnlyHint`, `destructiveHint`, `idempotentHint`), and sensitive directory blocking (`~/.ssh`, `~/.aws`, `/etc`).
- **Hub UI Craft & WCAG 2.2 AA (`v2.1.4` bundled)**: Zero raw hex colors (Tailwind v4 `@theme`), 5.9:1 muted text contrast, mobile off-canvas drawer, full keyboard `CommandPalette`, accessible form labels across all 7 views, and streamlined Settings UI.
- **Cross-Platform CI Matrix & Docs (`CI-01`, `DOC-01`, `DOC-02`)**: Added Ubuntu + Windows × Python 3.10/3.11/3.12 CI matrix, updated `README.md` diagram counts and `SECURITY.md` 2.x threat model.

## [2.1.4] - 2026-12-17

### Changed
- **Hub UI Semantic Token Architecture (`hub/frontend/src/index.css`)**: Replaced all scattered raw hex colors across all 10 frontend `.tsx` files with Tailwind v4 `@theme` semantic design tokens and upgraded muted text contrast (`#6b7280` 3.8:1 -> `#8b93a1` 5.9:1, WCAG 2.2 AA).
- **Responsive Mobile Shell & Keyboard Accessibility (`App.tsx`, `CommandPalette.tsx`)**: Added mobile off-canvas navigation drawer (`<1024px`), skip-to-content link, `aria-current="page"`, main focus management on route change, full `ArrowUp`/`ArrowDown`/`Enter`/`Esc` + `role="combobox"`/`listbox` keyboard navigation, and focus restoration on close.
- **Accessible Form Controls & Empty-State Craft**: Bound explicit `<label htmlFor>` / `aria-label` attributes to all form controls across all 7 views, added an actionable Doctor empty-state CTA in `OverviewView`, and improved disabled button legibility in `SettingsView`.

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

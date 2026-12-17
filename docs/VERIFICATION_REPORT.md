# engram-hub — Verification & Engineering Audit Report (`v2.2.3`)

> **Date:** 2026-12-17  
> **Version:** `2.2.3` (release hardening & `100/100` modular refactor pass)  
> **Environment:** Windows 11 · Python 3.11.9 · Node v26.13.1 · SQLite WAL + FTS5  
> **Scope:** End-to-end automated verification across 60 unit/integration/security tests, full static quality/architecture/security audit (`100/100`), MCP conformance, bilingual memory quality & 1,000-record scale benchmark, frontend TypeScript/a11y/anti-slop gates, live Doctor handshake, and PyPI wheel + SHA256SUMS + CycloneDX SBOM attestation.

---

## 1. Executive Verification Matrix

| Gate | Command | Result | Key Metrics |
| :--- | :--- | :---: | :--- |
| **Python Test Suite** | `python -m unittest discover -s tests -q` | **PASS** | **60 / 60 tests** (`8.83s`, exit `0`, `0` skipped) |
| **Full Multi-Language Audit** | `python tools/audit_runner.py . --full --no-record` | **PASS** | **100 / 100** (`critical=0`, `high=0`, `medium=0`, `low=0`, `info=0`) |
| **Single Version & Doc Sync** | `python tools/check_version_sync.py` | **PASS** | `ok: true` (`VERSION == 2.2.3 == MCP == AuditSchema == CLI --help == README`) |
| **Live Antigravity Doctor** | `python install.py --doctor` | **PASS** | `version_sync`, `mcp_config.json`, `skills.json`, `GEMINI.md`, `brain.db`, `mcp_handshake` all `[OK]` |
| **Skill & Token Integrity** | `python tools/skill_token_auditor.py . --fail-on high` | **PASS** | **100 / 100** (`0` findings across all 38 official skills) |
| **Secret Scanner** | `python tools/secret_scanner.py . --skip-tests --fail-on high` | **PASS** | **100 / 100** (`0` findings) |
| **License Compliance** | `python tools/license_compliance_auditor.py . --fail-on high` | **PASS** | **100 / 100** (`0` findings) |
| **Frontend TypeScript Check** | `npx tsc --noEmit` (in `hub/frontend`) | **PASS** | Exit `0` (`0` compiler errors) |
| **Frontend Anti-Slop** | `python tools/frontend_auditor.py hub/frontend/src --fail-on-critical` | **PASS** | **100 / 100** (`0` findings across 12 files, `0` raw hex colors) |
| **Frontend SEO & A11y** | `python tools/seo_a11y_auditor.py hub/frontend/src --fail-on high` | **PASS** | **100 / 100** (`0` findings, `5.9:1` muted contrast, WCAG 2.2 AA) |
| **Bilingual Memory Eval** | `python tools/bench_memory.py --scale 1000` | **PASS** | **`Recall@5 = 1.00`**, **`MRR = 1.00`** (6/6 queries rank #1) |
| **1,000-Record Scale Latency** | `python tools/bench_memory.py --scale 1000` | **PASS** | **`p50 = 1.75 ms`**, **`p95 = 9.53 ms`** (`ingest = 308.7 ms`) |
| **PyPI Wheel & Attestation** | `python -m build --wheel` + `twine check` + `release_attestation.py` | **PASS** | `engram_hub-2.2.3-py3-none-any.whl` (`1,859,681` bytes, `sha256: e2d3f97a...`), `SHA256SUMS.txt` & `sbom.json` verified |

---

## 2. Security Hardening Coverage

All P0, P1, and P2 security controls from the `2.2.x` backlog are enforced in code and covered by automated tests in `tests/test_security_hardening.py`, `tests/test_remaining_gaps.py`, and `tests/test_v223_hardening.py`:

| Control ID | Area | Implementation | Verified By |
| :--- | :--- | :--- | :--- |
| **SEC-01 / SEC-11** | Credential Transport & AST Scanner | Host-scoped GitHub Bearer tokens (`api.github.com`, `raw.githubusercontent.com`, `codeload.github.com`) with redirect stripping; AST resolves `import x as y`, `from x import y as z`, assignment aliases, `getattr(os, "system")`, and flags syntax errors (`PY_SYNTAX_ERROR`). | `test_sec01_*`, `test_sec01_ast_*` |
| **SEC-02 / API-02** | Secret Storage & MCP Redaction | GitHub token stored outside git in `~/.agent-brain/secrets.json` (`0o600` POSIX); `GET /api/mcp/servers` redacts secret env keys as `__REDACTED__` and `POST /api/mcp/servers` preserves existing secrets. | `test_sec02_*`, `test_api02_*` |
| **SEC-03 / PKG-01 / PKG-02** | Server-Side Install Gate & Rollback | `StagingManager` binds scan to tree SHA-256; `commit_staged()` enforces `critical` hard-block and `allow_high_risk` consistently across staged and catalog paths; atomic backup-before-replace on skills, workflows, and tools (`_atomic_replace_file`). | `test_sec03_*`, `test_pkg02_*` |
| **SEC-04 / SEC-15** | SSRF & IP-Pinned Connections | `resolve_and_validate_url()` blocks loopback/private/link-local/`169.254.169.254` IPv4/IPv6 and URL creds; custom `_PinnedHTTPHandler`/`_PinnedHTTPSHandler` + `ProxyHandler({})` in `hub/backend/http_transport.py` pin TCP to validated IP while keeping `Host`/SNI and re-pinning on redirects. | `test_sec04_*`, `test_sec15_*` |
| **SEC-05** | Resource Ceilings | 50 MB streaming download/upload caps (`64 KB` chunks, HTTP `413`), 2,000-file ZIP cap, 10 MB per-file cap, 16-level nesting limit. | `test_sec05_*` |
| **SEC-07 / SEC-10** | Origin & Browser Hardening | Exact `urlparse` `(scheme, hostname)` Origin validation + `Content-Security-Policy` & `Permissions-Policy`. | `test_sec07_and_sec10_*` |
| **SEC-12 / SUP-02 / REG-01** | Private Staging & Trust Tier | Private `~/.agent-brain/staging/` (`0o700`, 30m TTL); third-party `extra_registries` forced to `trust_tier="community"` with zero GitHub credentials. | `test_sup02_*` |
| **SEC-13** | External MCP Inspection | `scan_package()` marks 0-file packages `scan_status="not_scanned"`; `install_mcp_from_catalog()` blocks shell-wrapper invocations (`bash -c`, `cmd /c`, `powershell -c`) and returns `command`/`args`/`scan_status`. | `test_sec13_*` |
| **SEC-14** | Centralized Path Access Policy | Single `validate_workspace_path()` in `memory/path_policy.py` (re-exported by `tools/path_policy.py`) blocks UNC network paths (`\\server\share`), null bytes, sensitive credential directories (`.ssh`, `.aws`, `.gnupg`, `secrets.json`), OS system dirs (`System32`, `SysWOW64`, `/etc`), and outside-`ENGRAM_ALLOWED_ROOTS` access across MCP and all REST endpoints. | `test_sec14_*` |

---

## 3. Data Integrity, API, Updater & MCP Conformance

- **WAL-Safe Backups, Rotation & Verified Restore (`DATA-01`, `DATA-03`):** `backup_sqlite_db()` uses `sqlite3.Connection.backup()` + `PRAGMA integrity_check`; `rotate_backups(keep=10)` bounds disk usage; `restore_sqlite_db()` verifies integrity and schema before touching live `brain.db`.
- **Migrations, Atomic Import & Bounds (`DATA-02`, `DATA-05`, `DATA-08`, `API-01`):** Transactional `MIGRATIONS` runner in `memory/db_maintenance.py` with fail-closed guard on future `PRAGMA user_version`; pre-validated atomic `import_json()`; write-time secret redaction; `DEDUP_CANDIDATE_CAP = 200`; `FALLBACK_SCAN_CAP = 500`; REST pagination `limit` enforced at `1..100` (`422` on violation).
- **Updater Completeness (`REL-01`, `UPD-01`, `UPD-02`):** `CORE_UPDATE_ENTRIES` includes CLI, package bundle, `installer_adapters.py`, `pyproject.toml`, `profiles`, `docs`, `SECURITY.md`, and `CHANGELOG.md`; `perform_self_update()` tracks official skills in `skills/.engram_official_manifest.json` so deprecated official skills clean up without touching user custom skills.
- **MCP Conformance (`MCP-01`, `MCP-02`, `MCP-03`):** Documented in [MCP_COMPATIBILITY.md](./MCP_COMPATIBILITY.md) (`2025-03-26` & `2024-11-05`; `2026-07-28` scheduled for v3.x) with strict JSON-RPC 2.0 validation and tool annotations.

---

## 4. Static Quality & Architecture Refactor Disposition (`QA-02`)

All previously tracked Medium, Low, and Informational findings from `audit_runner.py --full` have been resolved (score **66/100 -> 100/100**, `0` findings):

| Module / Area | Refactor Applied | Post-Refactor Score |
| :--- | :--- | :---: |
| `hub/backend/app.py` | Split FastAPI endpoints into `APIRouter` modules (`routes_brain.py`, `routes_store.py`, `routes_system.py`, `hub_deps.py`), eliminating `GOD_MODULE_HIGH_FANOUT`, `OVERSIZED_FILE`, and `HIGH_CYCLOMATIC_COMPLEXITY`. | **100 / 100** |
| `hub/backend/github_engine.py` | Extracted IP-pinned HTTP/SSRF transport and streaming ZIP extraction to `hub/backend/http_transport.py`; split `perform_self_update()` into focused helpers. | **100 / 100** |
| `hub/backend/security_scanner.py` | Extracted `_collect_ast_aliases()` and declarative `_inspect_ast_call()` from `_scan_python_ast()`. | **100 / 100** |
| `memory/brain_store.py` | Extracted schema DDL, migrations, import validation/application, stats, and telemetry queries to `memory/db_maintenance.py`; split `search_memory()` into FTS and fallback helpers. | **100 / 100** |
| `installer_core.py` | Extracted `AntigravityAdapter`, marked-rules, and discovery helpers to `installer_adapters.py`; split `install_or_reconfigure()` into cohesive sync steps. | **100 / 100** |
| `engram_cli.py`, `update.py`, `tools/*`, `tests/test_mcp_server.py` | Replaced monolithic branches with dispatch tables / declarative stack rules, isolated IDE export caches (`DEFAULT_IGNORE_DIRS`), and split lifecycle tests cleanly. | **100 / 100** |

---

## 5. Deferred to `v3.x` (Explicit Scope Boundary)

The following three infrastructure initiatives remain intentionally scoped to **`v3.x`**:
1. **`SEC-02`:** OS/container-based full runtime sandbox for executing untrusted third-party tools.
2. **`SUP-01`:** Cryptographic Sigstore/Cosign release artifact signatures (current `2.2.x` ships `SHA256SUMS.txt` + CycloneDX `sbom.json`).
3. **`MCP-01` (`2026-07-28`):** Stateless MCP `2026-07-28` protocol migration once major IDE hosts ship native client support.

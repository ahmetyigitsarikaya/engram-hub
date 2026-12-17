# engram-hub — Verification & Engineering Audit Report (`v2.2.0`)

> **Date:** 2026-12-17  
> **Version:** `2.2.0`  
> **Environment:** Windows 11 · Python 3.11.9 · Node v26.13.1 · SQLite WAL + FTS5  
> **Scope:** Full automated verification across unit/integration tests, security hardening regression suite, MCP conformance, bilingual memory retrieval quality & scale benchmark, static auditors, frontend build/a11y, live Doctor handshake, and PyPI wheel + SBOM attestation.

---

## 1. Executive Verification Matrix

| Gate | Command | Result | Key Metrics |
| :--- | :--- | :---: | :--- |
| **Python Test Suite** | `python -m unittest discover -s tests -q` | **PASS** | **46 / 46 tests** (`10.94s`, exit `0`) |
| **Live Antigravity Doctor** | `python install.py --doctor` | **PASS** | `version_sync`, `mcp_config.json`, `skills.json`, `GEMINI.md`, `brain.db`, `mcp_handshake` all `[OK]` |
| **Skill & Token Integrity** | `python tools/skill_token_auditor.py . --fail-on high` | **PASS** | **100 / 100** (`0` findings across 38 official skills) |
| **Secret Scanner** | `python tools/secret_scanner.py . --skip-tests --fail-on high` | **PASS** | **100 / 100** (`0` findings) |
| **License Compliance** | `python tools/license_compliance_auditor.py . --fail-on high` | **PASS** | **100 / 100** (`0` findings) |
| **Frontend Anti-Slop** | `python tools/frontend_auditor.py hub/frontend/src --fail-on-critical` | **PASS** | **100 / 100** (`0` findings across 12 files, `0` raw hex colors) |
| **Frontend SEO & A11y** | `python tools/seo_a11y_auditor.py hub/frontend/src --fail-on high` | **PASS** | **100 / 100** (`0` findings, `5.9:1` muted contrast, WCAG 2.2 AA) |
| **Full Multi-Language Audit** | `python tools/audit_runner.py . --full --fail-on high --no-record` | **PASS** | **66 / 100** (`critical=0`, `high=0`, `medium=16`, `low=6`, `info=2`) |
| **Bilingual Memory Eval** | `python tools/bench_memory.py --scale 1000` | **PASS** | **`Recall@5 = 1.00`**, **`MRR = 1.00`** (6/6 queries rank #1) |
| **1,000-Record Scale Latency** | `python tools/bench_memory.py --scale 1000` | **PASS** | **`p50 = 2.79 ms`**, **`p95 = 15.38 ms`** (`ingest = 404.9 ms`) |
| **PyPI Wheel & Attestation** | `python -m build --wheel` + `twine check` + `release_attestation.py` | **PASS** | `engram_hub-2.2.0-py3-none-any.whl` valid, `SHA256SUMS.txt` & CycloneDX `sbom.json` verified |

---

## 2. Security Hardening Coverage (`tests/test_security_hardening.py`)

All P0 and core P1 findings from the engineering audit are implemented and locked by automated regression tests:

| Control ID | Area | Implementation | Verified By |
| :--- | :--- | :--- | :--- |
| **SEC-01** | Credential Transport | `Authorization: Bearer` attached **only** to `api.github.com`, `raw.githubusercontent.com`, `codeload.github.com`; stripped on cross-origin redirects (`hub/backend/github_engine.py`). | `test_sec01_token_never_sent_to_untrusted_host` |
| **SEC-02** | Secret Storage | `github_token` stored outside git in `~/.agent-brain/secrets.json` (`0o600` on POSIX) with auto-migration from legacy repo config. | `test_sec02_github_token_stored_outside_repo_config` |
| **SEC-03** | Server-Side Scanner Gate | `StagingManager` binds scan to tree SHA-256; `commit_staged()` re-hashes, hard-blocks `critical`, requires `allow_high_risk=True` for `high`. | `test_sec03_server_side_scanner_blocks_critical_and_tampering` |
| **SEC-04** | SSRF & URL Policy | `validate_remote_url()` enforces HTTPS by default, blocks URL credentials, resolves DNS to block loopback/private/link-local/`169.254.169.254` IPv4 & IPv6, and re-checks redirects. | `test_sec04_ssrf_url_policy_blocks_private_and_metadata_ips` |
| **SEC-05** | Resource Ceilings | 50 MB streaming download/upload limits (`64 KB` chunks, HTTP `413`), 2,000-file ZIP cap, 10 MB per-file cap, 16-level path depth cap. | `test_sec05_zip_file_count_limit_and_streaming_download_cap` |
| **SEC-07 / SEC-10** | Origin & CSP | Exact `urlparse` `(scheme, hostname)` Origin check (blocks `http://localhost.attacker.invalid`) + `Content-Security-Policy` & `Permissions-Policy`. | `test_sec07_and_sec10_exact_origin_check_and_csp_headers` |
| **SEC-08** | Sensitive Path Guard | MCP `_validate_target_path()` blocks `.ssh`, `.aws`, `.gnupg`, `.kube`, `/etc`, `/proc`, `/sys` and supports `ENGRAM_ALLOWED_ROOTS`. | `test_mcp02_mcp03_sec08_jsonrpc_validation_annotations_and_sensitive_paths` |
| **SEC-12 / PACK-03** | Private Staging & Rollback | Private `~/.agent-brain/staging/` (`0o700`, 30m TTL) and backup-before-replace atomic skill installation. | `hub/backend/registry_service.py` |

---

## 3. Data Integrity, Memory Quality & MCP Conformance

- **WAL-Safe Online SQLite Backups (`DATA-01`):** `backup_sqlite_db()` uses `sqlite3.Connection.backup()` + `PRAGMA integrity_check` in both `installer_core.py` and `hub/backend/github_engine.py`, verified with active uncheckpointed WAL writes.
- **Schema Versioning & Atomic Import (`DATA-02`, `DATA-03`):** `PRAGMA user_version = 2` tracked on initialization; `import_json()` validates all records and link relations upfront and writes inside a single atomic transaction.
- **Write-Time Redaction & Bounds (`DATA-05`, `DATA-08`):** `save_memory()` redacts API keys and private key blocks and enforces field length limits consistently across CLI, REST, and MCP.
- **Bounded Hybrid Search (`DATA-04`, `DATA-06`):** `memory/semantic_search.py` separates bilingual TR/EN normalization, concept clusters, and cosine scoring; fallback scans are capped at `FALLBACK_SCAN_CAP = 500` rows.
- **MCP Conformance (`MCP-01`, `MCP-02`, `MCP-03`):** Documented in [MCP_COMPATIBILITY.md](./MCP_COMPATIBILITY.md) and tested in [test_mcp_conformance_and_eval.py](../tests/test_mcp_conformance_and_eval.py) across `2025-03-26` and `2024-11-05`, including `-32600` / `-32601` / `-32602` error envelopes and `readOnlyHint` / `destructiveHint` tool annotations.

---

## 4. CI/CD, Supply Chain & Release Readiness

- **Pinned GitHub Actions (`CI-06`):** All third-party actions in `.github/workflows/tests.yml`, `validate-registry.yml`, and `publish-pypi.yml` are pinned to verified 40-character commit SHAs with `permissions: contents: read`, `timeout-minutes`, and `concurrency` cancellation.
- **Cross-Platform CI Matrix (`CI-01`, `CI-02`):** `tests.yml` runs across `ubuntu-latest` and `windows-latest` on Python `3.10`, `3.11`, and `3.12`, plus `skill_token_auditor.py`, `secret_scanner.py`, `license_compliance_auditor.py`, `frontend_auditor.py`, and `seo_a11y_auditor.py`.
- **Release Attestation (`PACK-01`):** `tools/release_attestation.py` generates and verifies `SHA256SUMS.txt` and CycloneDX `sbom.json` for every wheel/sdist build.

---

## 5. Hub UI & Accessibility Summary

- **Zero Raw Hex Colors:** All 10 frontend `.tsx` files consume Tailwind v4 `@theme` semantic tokens defined in `hub/frontend/src/index.css`.
- **WCAG 2.2 AA:** Muted text upgraded to `#8b93a1` (`5.9:1` contrast), explicit `<label htmlFor>` / `aria-label` on all form controls across all 7 views, skip-to-content link, mobile off-canvas navigation drawer (`390px` verified with `0` horizontal overflow), full keyboard `CommandPalette` (`↑/↓/Enter/Esc` + focus restoration), and streamlined Settings view with collapsible advanced source config.

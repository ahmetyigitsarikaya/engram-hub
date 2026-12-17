# Security Policy

## Local Security Model

`engram-hub` is designed as a **local-only** developer workbench with defense-in-depth across its web UI, package installer, memory store, and MCP server:

1. **Loopback-Only Network Binding:** `hub.py` binds strictly to `127.0.0.1` and never listens on external interfaces.
2. **Exact Host, Origin & Browser Hardening:** FastAPI middleware validates `Host` (`127.0.0.1` / `localhost`), parses `Origin` strictly by exact `(scheme, hostname)` (blocking lookalike origins such as `http://localhost.attacker.invalid`), and emits `Content-Security-Policy`, `Permissions-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer`.
3. **Per-Session Authentication:** Every `/api/*` endpoint (except unauthenticated `/api/health`) requires a per-session cryptographic `X-Hub-Token` verified via constant-time `hmac.compare_digest`.
4. **Host-Scoped Credentials & External Secret Storage:** Optional GitHub tokens are stored outside the Git repository in `~/.agent-brain/secrets.json` (with `0o600` permissions on POSIX) and attached **only** to trusted GitHub hosts (`api.github.com`, `raw.githubusercontent.com`, `codeload.github.com`). Cross-origin redirects strip `Authorization` headers and re-validate destinations.
5. **SSRF & Resource-Exhaustion Guards:** Remote URL fetches enforce HTTPS by default, reject embedded URL credentials, resolve DNS to block loopback/private/link-local/metadata IPv4 & IPv6 ranges, stream responses with a 50 MB byte ceiling, and enforce ZIP file-count, per-file size, path-depth, and zip-slip bounds.
6. **Fail-Closed Server-Side Package Gate:** External packages are staged in a private user directory (`~/.agent-brain/staging/`, `0o700` on POSIX), scanned by `hub/backend/security_scanner.py`, and bound to a deterministic tree SHA-256 hash. `commit_staged()` re-verifies the tree hash, hard-blocks `critical` findings, and requires explicit `allow_high_risk=True` for `high` findings. *(Note: static scanning provides risk indicators, not a runtime sandbox.)*
7. **WAL-Safe Backups & Write-Time Secret Redaction:** `brain.db` backups use SQLite's online `Connection.backup()` API verified with `PRAGMA integrity_check`; `save_memory()` redacts obvious API keys/private keys and enforces field length bounds.
8. **Scoped MCP Filesystem Access:** `memory/mcp_server.py` enforces strict JSON-RPC 2.0 validation, exposes tool risk annotations (`readOnlyHint`/`destructiveHint`), blocks sensitive credential directories (`~/.ssh`, `~/.aws`, `/etc`), and supports `ENGRAM_ALLOWED_ROOTS`.

## Supported Versions

Security fixes are applied to the latest **`2.x`** release on the `main` branch.

| Version | Supported |
| :--- | :--- |
| `2.2.x` | Yes (Active) |
| `2.0.x` – `2.1.x` | Upgrade to latest `2.2.x` |
| `1.x` | End of life |

## Reporting a Vulnerability

If you discover a security vulnerability (such as a scanner bypass, SSRF/redirect vector, zip-slip bug, Origin/CSRF bypass, or credential leak):

- **Do not** open a public issue with exploit details.
- Report it privately via GitHub Security Advisories on [`ahmetyigitsarikaya/engram-hub`](https://github.com/ahmetyigitsarikaya/engram-hub/security/advisories/new).
- Include reproduction steps, affected files, and (if possible) a minimal test case.

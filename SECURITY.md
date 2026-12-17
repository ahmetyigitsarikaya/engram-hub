# Security Policy

## Local Security Model

`engram-hub` is designed as a **local-only** developer workbench:

1. **Loopback-Only Network Binding:** `hub.py` binds strictly to `127.0.0.1` and refuses to listen on external interfaces.
2. **Host & Origin Validation:** FastAPI middleware validates `Host` (`127.0.0.1` / `localhost`) to prevent DNS rebinding and validates `Origin` to block cross-origin CSRF requests.
3. **Per-Session Authentication:** Every `/api/*` endpoint (except read-only `/api/health`) requires a per-session cryptographic `X-Hub-Token` checked via constant-time `hmac.compare_digest`.
4. **Pre-Install Static Security Gate:** External packages downloaded from GitHub URLs or uploaded via `.zip` are extracted with zip-slip and uncompressed-size limits into a temporary staging directory and scanned by `hub/backend/security_scanner.py` before installation:
   - Prompt injection & system-override phrases
   - Invisible zero-width / bidirectional Unicode smuggling characters
   - Credential/secret exfiltration instructions (`.env`, `~/.ssh`, etc.)
   - Python AST inspection (`eval`, `exec`, `subprocess(..., shell=True)`, unsafe deserialization, outbound network, path traversal)
5. **Non-Destructive Updates:** `install.py` and `update.py` never wipe `brain.db`, never overwrite unrelated MCP servers, and create timestamped `.bak` / rollback snapshots before modifying files.

## Supported Versions

Security fixes are applied to the latest `1.x` release on the `main` branch.

## Reporting a Vulnerability

If you discover a security vulnerability (such as a scanner bypass, zip-slip vector, CSRF/Origin bypass, or secret leak):

- **Do not** open a public issue with exploit details.
- Report it privately via GitHub Security Advisories on [`ahmetyigitsarikaya/engram-hub`](https://github.com/ahmetyigitsarikaya/engram-hub/security/advisories/new).
- Include reproduction steps, affected files, and (if possible) a minimal patch or test case.

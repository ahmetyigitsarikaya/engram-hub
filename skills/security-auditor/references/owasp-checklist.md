# OWASP & API Security Checklist

- **A01 Broken Access Control**: Object-level ownership checked in service layer? Admin routes enforce role checks? Path traversal blocked with `resolve().is_relative_to(base)`?
- **A02 Cryptographic Failures**: Passwords hashed with Argon2id/bcrypt? Secrets loaded from env/vault? Constant-time comparisons for HMAC/API keys?
- **A03 Injection**: 100% parameterized queries? No `eval()`, `exec()`, `pickle.loads()`, `yaml.load()` (use `safe_load`), or `subprocess(..., shell=True)` on user data?
- **A04 Insecure Design**: Rate limiting on auth/OTP/password-reset? Idempotency on financial writes? File upload size/MIME/magic-byte validation + random filenames?
- **A05 Security Misconfiguration**: `DEBUG=False` in prod? Explicit CORS allowlist? Minimal error details on `500`?
- **A07 Auth Failures**: JWT `alg` pinned? Refresh token rotation & revocation? Session regenerated on login?
- **A10 SSRF**: Outbound user-provided URLs restricted to `http/https`, DNS resolved & blocked against loopback/link-local/RFC1918/metadata (`169.254.169.254`)?

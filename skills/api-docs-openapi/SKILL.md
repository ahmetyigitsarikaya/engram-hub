---
name: api-docs-openapi
description: >-
  Author accurate, contract-first OpenAPI 3.1 specifications, realistic
  request/response examples, complete error catalogs, auth schemes, and webhook
  contracts that stay synchronized with backend code and power typed SDK
  generation.
triggers:
  - openapi
  - swagger
  - api docs
  - endpoint documentation
  - webhook spec
tools:
  - tools/project_scanner.py
  - memory:search_memory
priority: medium
---

# OpenAPI 3.1 & API Documentation Standards

API documentation is an executable contract, not stale prose. Every documented endpoint must match actual runtime schemas, status codes, and auth requirements.

## 1. Contract-First OpenAPI 3.1 Rules
- **Deterministic `operationId`**: Use clean `verbResource` identifiers (`listProjects`, `createInvoice`, `revokeSession`) so generated TypeScript/Python SDKs produce ergonomic method names.
- **Explicit Auth & Security Schemes**: Define `components.securitySchemes` (Bearer JWT, API Key, Cookie) and declare security requirements per endpoint (marking public routes explicitly with `security: []`).
- **Complete Error Catalog**: Document `400`, `401`, `403`, `404`, `409`, `422`, `429`, and `500` using a shared `$ref: '#/components/schemas/ErrorEnvelope'`.
- **Realistic Domain Examples**: Provide realistic values (`"ada.lovelace@acme.dev"`, `"inv_01J..."`, ISO-8601 UTC dates), never `"string"` / `0` / `"foo"` placeholders.
- **Pagination & Rate-Limit Headers**: Document cursor parameters (`cursor`, `limit`), `next_cursor`, and `X-RateLimit-*` / `Retry-After` response headers.

## 2. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** document only `200 OK` and omit validation/auth error schemas.
- **NEVER** leave hand-edited OpenAPI YAML drifting out of sync with Pydantic/Zod route schemas—prefer auto-export + contract validation in CI.
- **NEVER** include real tokens, production emails, or internal IP addresses in examples.

## 3. Memory Usage (`agent-brain`)
- Reuse shared `ErrorEnvelope`, pagination, and webhook signature OpenAPI component fragments stored in `backend_module`.

## 4. Pre-Delivery Verification Checklist
- [ ] OpenAPI spec parses cleanly with zero broken `$ref` pointers.
- [ ] Every endpoint has `summary`, `operationId`, typed request/response schemas, realistic examples, and error responses.
- [ ] Auth schemes and pagination contracts match actual backend implementation.

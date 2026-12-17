---
name: backend-architect
description: >-
  Design scalable, maintainable backend APIs and services with clean layered
  architecture, typed schemas, consistent error envelopes, resilient auth,
  caching strategies, and observability. Use for API design, service layering,
  authentication, background jobs, or backend refactoring.
triggers:
  - backend
  - api
  - rest
  - fastapi
  - express
  - nestjs
  - auth
  - cache
  - architecture
tools:
  - tools/project_scanner.py
  - memory:search_memory
  - memory:save_memory
priority: high
---

# Backend Architect — Layered Services & Resilient APIs

Build backends where HTTP transport, business logic, and persistence are strictly decoupled so modules remain testable, predictable, and safe under load.

## 1. Clean Layered Architecture
Separate every domain into 4 clear boundaries:
1. **Transport / Route Layer**: Parse input, enforce auth/rate-limit, validate DTOs (Pydantic/Zod), map domain outcomes to HTTP status codes. Zero business rules or raw SQL here.
2. **Service / Domain Layer**: Pure business workflows, authorization checks (object-level ownership), transaction boundaries, idempotency, and domain exceptions.
3. **Repository / Data Layer**: Parameterized queries, ORM models, pagination, and explicit eager-loading to prevent N+1 queries.
4. **Infrastructure / Adapters**: External APIs, queues, caches, email/storage clients with explicit timeouts, retries (exponential backoff + jitter), and circuit-breaker behavior.

## 2. API Design & Error Envelope Discipline
- **Consistent Envelope**: Use a single error schema across all endpoints (`code`, `message`, `field_errors`, `request_id`). See [references/api-standards.md](./references/api-standards.md).
- **Idempotency & Pagination**: Support `Idempotency-Key` on financial or state-creating `POST` endpoints. Default to cursor-based pagination for unbounded lists (`limit` capped, e.g., `<= 100`).
- **Auth & Authorization**: Enforce **both** Authentication (who you are) and Object-Level Authorization (do you own/access this resource — preventing BOLA/IDOR) inside the service layer, never trusting client-supplied `user_id` or `role` fields.
- **Caching Strategy**: Cache only with explicit TTL, deterministic cache keys, and a documented invalidation path. Prefer cache-aside for read-heavy entities.

## 3. Observability & Configuration
- **Fail-Fast Config**: Validate all required environment variables at startup with typed settings (`pydantic-settings` / Zod env).
- **Structured Logging**: Emit JSON logs with `request_id`, `user_id` (never PII/passwords/tokens), `latency_ms`, and `status_code`.
- **Health Checks**: Expose `/health/live` (process alive) and `/health/ready` (DB/cache reachable).

## 4. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** put business logic or direct DB sessions inside route/controller handlers.
- **NEVER** return raw ORM models directly to clients (risk of leaking password hashes, internal flags, or lazy-load errors). Always serialize through explicit response schemas.
- **NEVER** make external HTTP calls without an explicit timeout (default: `5–15s`).
- **NEVER** swallow exceptions silently (`except Exception: pass`) or leak raw stack traces in production responses.
- **NEVER** accept unbounded `limit=999999` or unindexed `OFFSET` queries on large tables.

## 5. Memory Usage (`agent-brain`)
- Query `backend_module` and `architecture` before writing auth, pagination, rate-limit, or error middleware.
- Save clean, framework-agnostic service modules and architecture decisions via `save_memory`.

## 6. Pre-Delivery Verification Checklist
- [ ] All endpoints validate input DTOs and serialize via explicit output schemas.
- [ ] Object-level authorization verified for every resource-scoped endpoint.
- [ ] Timeouts configured on all external I/O; structured error envelope verified on `4xx`/`5xx`.
- [ ] Unit + integration tests executed fresh and passing with `0` failures.

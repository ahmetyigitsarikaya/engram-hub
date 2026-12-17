---
name: fullstack-integrator
description: >-
  Guarantee end-to-end type safety, synchronized Frontend-Backend API contracts,
  environment variable hygiene, CORS/auth cookie alignment, and consistent UI
  loading/error/empty states across the full stack.
triggers:
  - fullstack
  - integration
  - contract
  - api client
  - cors
  - env
  - types
  - end-to-end
tools:
  - tools/project_scanner.py
  - memory:search_memory
priority: high
---

# Full-Stack Integrator — End-to-End Contract & Flow Cohesion

Eliminate the most common source of production bugs: silent drift between Backend responses and Frontend expectations.

## 1. Single Source of Truth for Contracts
- **Schema First**: Generate TypeScript client types directly from OpenAPI (`openapi-typescript`) or share Zod/Pydantic contracts. Never hand-maintain divergent duplicate interfaces across repos.
- **Explicit API Client**: Centralize HTTP calls in one typed client (`apiClient`) handling base URLs, auth headers/cookies (`credentials: "include"`), `request_id` correlation, typed error parsing, and cancellation (`AbortController`). See [templates/api-contract.ts](./templates/api-contract.ts).
- **Date, Currency & Null Conventions**: Standardize ISO-8601 UTC timestamps on the wire, integer minor units (cents/kuruş) for currency, and explicit nullable semantics (`null` vs omitted).

## 2. Environment & Auth Boundary Hygiene
- **Zero Secret Leakage to Browser**: Only explicitly public variables (`NEXT_PUBLIC_*`, `VITE_*`) may enter frontend bundles. Validate `.env.example` stays in sync with both server and client schemas.
- **Auth & CORS Alignment**: Align `Access-Control-Allow-Origin` (explicit allowlist, never `*` with credentials), `SameSite`, `HttpOnly`, and `Secure` cookie attributes across local dev and production.
- **Complete UI State Coverage**: Every async data flow MUST explicitly handle `loading` (layout-matched skeleton), `empty` (actionable), `error` (mapped from backend error envelope with retry), and `success`.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** cast API responses to `as any` or skip runtime validation on untrusted external payloads.
- **NEVER** hardcode `http://localhost:8000` inside components; route through typed env config or dev proxy.
- **NEVER** expose backend database error strings or raw stack traces directly in UI toast notifications.
- **NEVER** ship a form without both client-side UX validation and server-side `field_errors` mapping.

## 4. Memory Usage (`agent-brain`)
- Recall project env conventions and typed API client helpers from `architecture` / `snippet` memories.

## 5. Pre-Delivery Verification Checklist
- [ ] Frontend types regenerated or verified against Backend OpenAPI/schemas (`tsc --noEmit` exits `0`).
- [ ] `.env.example` updated with every newly introduced variable (no real secrets).
- [ ] Auth, CORS, and error-envelope flows tested end-to-end (happy path + `401`/`422`/`500`).

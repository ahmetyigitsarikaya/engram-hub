---
name: typescript-node-craft
description: >-
  Engineer strict TypeScript and Node.js/Bun services with sound compiler flags
  (noUncheckedIndexedAccess, exactOptionalPropertyTypes), discriminated unions,
  ESM/CJS hygiene, runtime schema validation (Zod), and resilient error handling.
triggers:
  - typescript
  - node
  - bun
  - esm
  - cjs
  - zod
  - tsconfig
  - strict types
tools:
  - tools/security_code_auditor.py
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# TypeScript & Node.js/Bun Craft

Types disappear at runtime. Combine strict compile-time modeling with explicit runtime validation at every I/O boundary.

## 1. Strict Compiler & Type Modeling
- **Strict Baseline**: Enable `"strict": true`, `"noUncheckedIndexedAccess": true`, `"noImplicitOverride": true`, and `"verbatimModuleSyntax": true` (see [references/tsconfig-strict.json](./references/tsconfig-strict.json)).
- **Discriminated Unions Over Optional Bags**: Model state machines as `{ status: "ok"; data: T } | { status: "error"; code: string }` instead of `{ loading?: boolean; data?: T; error?: string }`.
- **Exhaustiveness Checks**: Guard `switch` blocks over unions with `const _exhaustive: never = value;` so adding a new variant fails compilation immediately.
- **Runtime Boundary Validation**: Parse all HTTP bodies, env vars, query params, and JSON files through `zod` / `valibot` schemas rather than trusting `as MyType`.

## 2. ESM/CJS Hygiene & Runtime Discipline
- **Explicit Module Strategy**: Prefer native ESM (`"type": "module"`) with explicit import extensions where required by NodeNext; avoid mixing `require()` and `import` unpredictably.
- **Abortable & Bounded I/O**: Pass `AbortSignal.timeout(ms)` to `fetch()` calls; handle `SIGINT`/`SIGTERM` cleanly to close HTTP servers and DB pools.
- **Structured Errors**: Throw `Error` subclasses with `cause` (`new AppError("msg", { cause: err })`); never throw plain strings or swallow rejected promises.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** scatter `as any`, `@ts-ignore`, or non-null `!` assertions to silence compiler errors.
- **NEVER** use synchronous `fs.readFileSync` / `crypto.pbkdf2Sync` inside hot request handlers.
- **NEVER** leave floating unawaited promises (`void` only when explicitly logged/caught).
- **NEVER** trust `Object.assign` or spread of `req.body` directly into DB updates (mass assignment).

## 4. Verification Commands
```bash
npx tsc --noEmit
npx eslint .
npm test
```

## 5. Pre-Delivery Checklist
- [ ] `tsc --noEmit` exits `0` with zero new `any` or `@ts-ignore` suppressions.
- [ ] External inputs validated at runtime (Zod/Valibot); `fetch` calls use timeouts/AbortSignal.
- [ ] Linter and test suite executed fresh and passing.

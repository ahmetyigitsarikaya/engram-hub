---
name: performance-optimizer
description: >-
  Measure-first performance engineering across frontend bundles, React/DOM
  rendering, database queries (N+1, indexing), API latency, caching, and memory
  leaks. Never optimize blindly—profile, set budgets, fix bottlenecks, verify
  delta.
triggers:
  - performance
  - slow
  - optimize
  - bundle
  - re-render
  - memory leak
  - n+1
  - latency
  - profiling
tools:
  - tools/project_scanner.py
  - memory:search_memory
priority: medium
---

# Performance Optimizer — Measure-First Engineering

**Rule #1**: Measure before optimizing, and measure again after. Premature micro-optimizations add complexity without moving real latency or resource budgets.

## 1. Frontend Performance
- **Bundle Discipline**: Audit chunk sizes (`vite-bundle-visualizer` / `@next/bundle-analyzer`), lazy-load heavy routes/editors/charts, prefer native Web APIs over bloated utility libraries, and tree-shake icon imports.
- **Render Hygiene**: Eliminate cascading re-renders by colocalizing state, stabilizing context values, virtualizing long lists (>100 rows), and avoiding object/function recreation in hot loops.
- **Media & Network**: Serve AVIF/WebP with `srcset`, `loading="lazy"` below the fold, `fetchpriority="high"` on LCP hero, and eliminate request waterfalls via parallel `Promise.all` or server-side batching.

## 2. Backend & Database Performance
- **Eliminate N+1 Queries**: Detect loop-induced queries via SQL logging; replace with eager joins, `IN (...)` batching, or DataLoader patterns.
- **Index-Backed Pagination**: Prefer keyset/cursor pagination (`WHERE id < ? ORDER BY id DESC LIMIT N`) over deep `OFFSET` scans.
- **Memory & Concurrency**: Stream large files/exports instead of buffering entire payloads in RAM; reuse HTTP/DB connection pools; release listeners, timers, and file handles cleanly.

See [references/perf-budgets.md](./references/perf-budgets.md) for concrete thresholds.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** sprinkle `useMemo` / `useCallback` everywhere without profiling—it often hurts readability and memory for trivial computations.
- **NEVER** cache unbounded user-keyed data in process RAM without an LRU cap and TTL (guaranteed memory leak).
- **NEVER** run synchronous blocking I/O or CPU-heavy compression directly on an async event loop thread.

## 4. Memory Usage (`agent-brain`)
- Record verified before/after profiling wins and caching/query optimization patterns in `architecture` or `bugfix`.

## 5. Pre-Delivery Verification Checklist
- [ ] Baseline metric recorded before change and improved metric verified after change.
- [ ] Zero N+1 queries or unbounded in-memory caches introduced.
- [ ] Frontend bundle and CWV budgets respected; all tests still pass.

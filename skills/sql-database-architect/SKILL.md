---
name: sql-database-architect
description: >-
  Architect relational and NoSQL data layers across PostgreSQL/PostGIS,
  SQLite/FTS5, MySQL, Redis, and MongoDB using EXPLAIN ANALYZE, composite &
  partial indexing, transaction isolation, and lock-contention control.
triggers:
  - postgres
  - postgis
  - sqlite
  - fts5
  - mysql
  - redis
  - mongodb
  - explain analyze
  - composite index
  - transaction isolation
tools:
  - tools/sql_schema_auditor.py
  - memory:search_memory
priority: high
---

# SQL & Multi-Engine Database Architect

Design schemas around **access patterns, invariants, and query plans**—not accidental ORM defaults.

## 1. Relational Modeling & Indexing Discipline
- **Enforce Invariants at the DB Layer**: Use `NOT NULL`, `UNIQUE`, `CHECK`, and `FOREIGN KEY` constraints so bad data cannot enter via scripts, migrations, or concurrent writers.
- **Composite Index Left-Prefix Rule**: Order columns by `equality` filters first (`tenant_id, status`), then `range/sort` (`created_at DESC`). Use partial indexes (`WHERE deleted_at IS NULL`) and covering indexes (`INCLUDE (...)`) on hot read paths.
- **Verify Plans with `EXPLAIN (ANALYZE, BUFFERS)`**: Never guess why a query is slow. Inspect actual row estimates vs real rows, sequential scans on large tables, and external disk sorts.
- **SQLite / FTS5 Best Practices**: Enable `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, and keep FTS5 virtual tables synchronized atomically inside transactions.

## 2. Transactions, Isolation & Polyglot Stores
- **Keep Transactions Short**: Never hold an open DB transaction across external HTTP calls, email sends, or file uploads.
- **Concurrency Control**: Use optimistic locking (`version` column + `WHERE version = ?`) for UI edits, or `SELECT ... FOR UPDATE SKIP LOCKED` for job queues.
- **Redis & MongoDB Hygiene**: Every Redis key needs a namespace prefix and explicit TTL (unless durable state); every MongoDB query pattern needs a matching compound index and bounded document growth (avoid unbounded embedded arrays).
- See [references/indexing-isolation.md](./references/indexing-isolation.md).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use `SELECT *` in production queries (breaks covering indexes and leaks newly added sensitive columns).
- **NEVER** paginate deep lists with `OFFSET 100000`—use keyset/cursor pagination (`WHERE (created_at, id) < (?, ?)`).
- **NEVER** store comma-separated foreign keys in a single `TEXT` column when relational joins are needed.
- **NEVER** ignore foreign-key index creation (causes full-table scans on parent `DELETE`).

## 4. Verification Commands
```bash
python tools/sql_schema_auditor.py . --fail-on high
# PostgreSQL: psql -c "EXPLAIN (ANALYZE, BUFFERS) <query>;"
# SQLite: sqlite3 app.db "EXPLAIN QUERY PLAN <query>;"
```

## 5. Pre-Delivery Checklist
- [ ] Every hot query path verified with `EXPLAIN` (no unintended seq scans).
- [ ] `tools/sql_schema_auditor.py` passes with `0` critical/high findings.
- [ ] Transactions kept minimal; no external I/O inside DB locks.

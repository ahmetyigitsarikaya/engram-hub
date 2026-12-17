---
name: database-migrations
description: >-
  Design relational schemas, composite indexes, and zero-downtime
  expand-and-contract migrations with safe rollback paths, lock awareness, and
  N+1 query elimination across PostgreSQL, MySQL, and SQLite.
triggers:
  - migration
  - schema
  - sql
  - postgres
  - sqlite
  - alembic
  - prisma
  - index
  - database
tools:
  - memory:search_memory
  - memory:save_memory
priority: high
---

# Database Migrations & Schema Integrity

Schema changes are the highest-risk operation in production systems. Treat every migration as an irreversible-by-default production change that must be backward-compatible with currently running application code.

## 1. Expand-and-Contract Pattern (Zero-Downtime)
When renaming or changing a column/table in production, NEVER do a destructive in-place rename:
1. **Expand**: Add the new nullable column/table; deploy code that dual-writes to both old and new columns.
2. **Backfill**: Populate historical rows in bounded batches (e.g., `1,000–5,000` rows per transaction with short pauses) to avoid table locks and WAL bloat.
3. **Switch Reads**: Deploy code reading from the new column with fallback, then enforce `NOT NULL` using `NOT VALID` + `VALIDATE CONSTRAINT` (PostgreSQL).
4. **Contract**: In a subsequent release, stop writing the old column and drop it safely.

## 2. Indexing & Query Discipline
- **Lock-Safe Indexing**: On PostgreSQL, build indexes on live tables with `CREATE INDEX CONCURRENTLY` (outside a transaction block).
- **Composite Index Order**: Place equality columns (`WHERE tenant_id = ? AND status = ?`) before range/sort columns (`created_at DESC`).
- **Foreign Keys & Constraints**: Index every foreign-key column used in joins or cascades. Enforce business invariants (uniqueness, non-negative amounts, enum checks) at the DB level—not just in app code.
- **N+1 Prevention**: Inspect ORM queries (`EXPLAIN ANALYZE` / SQL logging) and use explicit `joinedload`/`selectinload`/`include` for collection relations.

See [references/zero-downtime-checklist.md](./references/zero-downtime-checklist.md).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** edit an already-applied migration file in shared branches or production; always author a new forward migration.
- **NEVER** add a `NOT NULL` column with a volatile default without verifying table-rewrite lock behavior on the target DB engine.
- **NEVER** run full-table backfill updates inside a single giant migration transaction.
- **NEVER** mix schema DDL and ad-hoc manual production data fixes without a recorded, idempotent script.

## 4. Memory Usage (`agent-brain`)
- Record recurring schema patterns (multi-tenant indexing, soft-delete partial unique indexes, FTS5 triggers) in `architecture` or `backend_module`.

## 5. Pre-Delivery Verification Checklist
- [ ] Migration tested cleanly: `upgrade -> downgrade -> upgrade` on a fresh/seeded DB.
- [ ] Every new query path checked for index coverage (zero unintended sequential scans on large tables).
- [ ] Zero destructive drops bundled with incompatible app code in the same release.

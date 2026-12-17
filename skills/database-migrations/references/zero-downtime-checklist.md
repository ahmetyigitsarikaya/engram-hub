# Zero-Downtime Migration Checklist

| Operation | Safe Approach | Dangerous Approach |
| :--- | :--- | :--- |
| Add column | Add nullable (or constant default on PG 11+) | `NOT NULL` with volatile expression default |
| Rename column | Expand -> dual-write -> backfill -> switch -> contract | `ALTER TABLE RENAME COLUMN` directly |
| Add index (PG) | `CREATE INDEX CONCURRENTLY` | `CREATE INDEX` locking writes on hot table |
| Add `NOT NULL` (PG) | `CHECK (col IS NOT NULL) NOT VALID` -> `VALIDATE CONSTRAINT` | Direct `SET NOT NULL` full table scan lock |
| Drop column | Stop reading/writing in deploy N; drop in deploy N+1 | Drop in same deploy as code removal |
| Backfill data | Batched script (`1000–5000` rows/tx, idempotent) | Single `UPDATE` across millions of rows |

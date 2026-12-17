---
name: data-engineering-etl
description: >-
  Design idempotent, auditable ETL/ELT data pipelines with explicit schema
  evolution, batch vs streaming trade-offs, Parquet/Apache Arrow storage,
  partitioning, and automated data-quality validation gates.
triggers:
  - etl
  - elt
  - pipeline
  - parquet
  - arrow
  - duckdb
  - polars
  - streaming
  - batch
  - data quality
tools:
  - tools/sql_schema_auditor.py
  - memory:search_memory
priority: medium
---

# Data Engineering & ETL Pipelines

Every pipeline WILL be re-run after a partial failure. Idempotency and schema validation are non-negotiable.

## 1. Idempotent Pipeline & Storage Architecture
- **Deterministic Re-Runs**: Partition outputs by logical event date (`dt=YYYY-MM-DD`) and write atomically (write to staging path -> validate -> swap partition, or SQL `MERGE` / `INSERT ... ON CONFLICT DO UPDATE`). Re-running the same date window twice MUST produce the exact same rows without duplicates.
- **Columnar Formats (Parquet / Arrow)**: Prefer Parquet (with Zstd/Snappy compression) over CSV/JSON for analytical datasets—preserves strict types, enables predicate pushdown, and cuts storage/I/O by 5–10x. Use Polars/DuckDB for single-node datasets before reaching for distributed Spark clusters.
- **Batch vs Streaming**: Default to micro-batch/scheduled batch unless sub-minute freshness is a proven business requirement; when streaming, handle late-arriving events via watermarks and dead-letter queues (DLQ).

## 2. Schema Evolution & Data Quality Gates
- **Explicit Contracts**: Validate incoming batches against typed schemas (row count bounds, nullability, primary-key uniqueness, domain value ranges, referential integrity) *before* promoting to downstream gold/serving tables.
- **Backward-Compatible Evolution**: Add nullable columns freely; never silently change column data types or semantics without versioned tables/views.
- **Lineage & Watermarks**: Record `ingested_at_utc`, `source_file`/`batch_id`, and high-watermark offsets for every run.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use naive `INSERT` without deduplication keys on re-runnable jobs (guaranteed duplicate inflation on retry).
- **NEVER** parse huge CSVs/JSONs into giant Python lists of dicts when streaming chunks or Arrow/DuckDB can process them in constant RAM.
- **NEVER** silently drop malformed records—route them to a quarantined DLQ table with error reasons and alert on spike thresholds.

## 4. Verification Commands
```bash
pytest -q
# Run idempotency check: execute pipeline twice on fixture input and assert identical row counts & checksums
```

## 5. Pre-Delivery Checklist
- [ ] Double-run idempotency test passes with zero duplicate rows.
- [ ] Schema, nullability, uniqueness, and freshness checks run before promotion.
- [ ] Malformed rows quarantined to DLQ with structured error metadata.

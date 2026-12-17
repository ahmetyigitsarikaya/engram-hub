# Indexing & Transaction Isolation Reference

| Isolation Level | Prevents Dirty Read | Prevents Non-Repeatable Read | Prevents Phantom / Write Skew |
| :--- | :---: | :---: | :---: |
| Read Committed (PG default) | Yes | No | No |
| Repeatable Read (PG/MySQL) | Yes | Yes | PG: Snapshot (write skew possible) |
| Serializable | Yes | Yes | Yes (retry on `40001` serialization failure) |

- **PostGIS**: Always create a `GIST` index on `geometry`/`geography` columns and use `ST_DWithin` (index-backed) instead of `ST_Distance(...) < N`.

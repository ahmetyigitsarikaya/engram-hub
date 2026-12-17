# Engineering Performance Budgets

| Metric | Target Budget | Investigation Trigger |
| :--- | :--- | :--- |
| Initial JS Bundle (gzipped) | `<= 150 KB` | `> 250 KB` |
| LCP (Largest Contentful Paint) | `<= 2.5 s` | `> 2.5 s` |
| INP (Interaction to Next Paint) | `<= 200 ms` | `> 200 ms` |
| CLS (Cumulative Layout Shift) | `<= 0.10` | `> 0.10` |
| API p95 Latency (CRUD read) | `<= 120 ms` | `> 300 ms` |
| DB Queries per List Endpoint | `<= 3` (constant) | Scales with `N` (N+1) |

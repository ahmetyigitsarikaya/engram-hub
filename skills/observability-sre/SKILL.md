---
name: observability-sre
description: >-
  Instrument production services with structured JSON logging, OpenTelemetry
  trace correlation, RED/USE metrics and SLOs, liveness/readiness probes,
  graceful shutdown draining, and actionable incident runbooks.
triggers:
  - observability
  - sre
  - logging
  - opentelemetry
  - otel
  - metrics
  - slo
  - health probe
  - graceful shutdown
  - runbook
tools:
  - memory:search_memory
priority: high
---

# Observability & Site Reliability Engineering (SRE)

If you cannot answer *"what broke, for whom, and since when?"* within 60 seconds, the system is not production-ready.

## 1. Three Pillars with Strict Correlation
- **Structured JSON Logs**: Emit machine-parseable JSON containing `timestamp` (ISO-8601 UTC), `level`, `service`, `request_id`, `trace_id`, `span_id`, `latency_ms`, and `status_code`. Never log passwords, tokens, session cookies, or raw PII.
- **OpenTelemetry Tracing**: Propagate W3C `traceparent` headers across HTTP, queue, and DB calls so a single user request traces end-to-end.
- **RED & USE Metrics + SLOs**: Track **R**ate, **E**rrors, and **D**uration (p50/p95/p99) per route; define concrete SLOs (e.g., `99.9%` of requests `< 300ms` over 30 days) and alert on **symptoms / burn rate**, not noisy single-CPU spikes.

## 2. Health Probes, Graceful Shutdown & Runbooks
- **Split Health Endpoints**:
  - `/health/live`: Process is alive and event loop is responsive (never checks external dependencies—prevents cascading restart storms).
  - `/health/ready`: Critical dependencies (DB/cache) are reachable and migrations are applied.
- **Graceful Shutdown**: On `SIGTERM`, flip `/health/ready` to `503`, stop accepting new connections, drain in-flight requests within a bounded timeout (e.g., `15s`), flush telemetry/logs, and close DB pools.
- **Runbooks**: Every high-severity alert links directly to a short runbook ([templates/incident-runbook.md](./templates/incident-runbook.md)).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use high-cardinality labels (`user_id`, `request_id`, raw URLs with UUIDs) as Prometheus metric labels (causes memory explosion).
- **NEVER** put database checks inside `/health/live` (Kubernetes/Docker will kill-loop healthy pods during transient DB blips).
- **NEVER** log full `Authorization` headers or request bodies blindly.

## 4. Verification Commands
```bash
# Verify /health/live and /health/ready responses + structured JSON log format
pytest -q
```

## 5. Pre-Delivery Checklist
- [ ] Every log line is valid structured JSON with `request_id` / `trace_id` and zero secrets/PII.
- [ ] `/health/live` and `/health/ready` separated; `SIGTERM` graceful drain tested.
- [ ] Alerts tied to actionable symptoms and linked to runbooks.

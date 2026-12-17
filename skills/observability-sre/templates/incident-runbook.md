# Incident Runbook Template

- **Alert / Symptom**: `<Name and exact threshold>`
- **Impact**: `<Who/what is degraded>`
- **Quick Triage (First 2 Minutes)**:
  1. Check `/health/ready` and recent deploys (`git log -n 5` / CI history).
  2. Filter logs by `level="error"` and `trace_id`.
  3. Check DB connection pool saturation and upstream latency.
- **Immediate Mitigation**: `<Rollback command / feature flag / scale action>`
- **Escalation & Postmortem**: Record root cause + preventive action in `agent-brain` (`bugfix`).

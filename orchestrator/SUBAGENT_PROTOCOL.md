# Subagent Handoff & Verification Protocol

This protocol eliminates context loss between the Orchestrator and specialist subagents (Backend, Frontend, Security, QA) and enforces deterministic quality gates before any work is accepted.

## 1. Standard Handoff Envelope (Orchestrator -> Subagent)

Every delegated task MUST include a compact, self-contained Handoff Envelope. Do not dump raw conversation transcripts; pass structured state.

```yaml
handoff:
  task_id: "TASK-001"
  from_agent: "orchestrator"
  to_role: "backend-architect | frontend-craft | security-auditor | qa-code-reviewer"
  active_skills:
    - "skills/backend-architect/SKILL.md"
  objective: "One-sentence concrete outcome with measurable success criteria."
  scope_files:
    read: ["src/models/user.py", "src/api/deps.py"]
    write: ["src/api/routes/sessions.py", "tests/test_sessions.py"]
  forbidden_paths:
    - "migrations/versions/*"
    - "frontend/src/styles/tokens.css"
  memory_context:
    - id: 12
      summary: "Project uses opaque error codes + RFC 7807 Problem Details."
  contract_ref: "See Section 2 (API Contract)"
  verification_command: "pytest tests/test_sessions.py -q"
```

## 2. Subagent Return Envelope (Subagent -> Orchestrator)

Every specialist MUST close its turn with this exact structured status block:

```yaml
result:
  task_id: "TASK-001"
  status: "COMPLETE | BLOCKED | NEEDS_REVIEW"
  files_modified:
    - "src/api/routes/sessions.py"
  files_created:
    - "tests/test_sessions.py"
  contract_changes: "None | <explicit diff if API/schema changed>"
  verification:
    command: "pytest tests/test_sessions.py -q"
    exit_code: 0
    summary: "6 passed in 0.42s"
  blockers: []
  memory_candidates:
    - category: "backend_module"
      title: "Cursor pagination helper for SQLAlchemy"
      reason: "Reusable across FastAPI services"
```

**Fail-Fast Rule**: If a subagent hits an unresolved dependency, missing env secret, or contradictory contract, it MUST return `status: BLOCKED` immediately with the exact blocker and smallest remediation option—never loop blindly or invent workarounds outside `scope_files.write`.

## 3. Frontend <-> Backend API Contract Template

Freeze this contract BEFORE parallel Backend and Frontend implementation begins. Neither side may deviate without an Orchestrator-approved revision.

```markdown
### Endpoint Contract: `<METHOD> /api/v1/<resource>`

- **Auth**: `Bearer JWT` | `Session Cookie (HttpOnly, SameSite=Lax)` | `Public`
- **Rate Limit / Idempotency**: `<e.g., Idempotency-Key header required for POST>`
- **Request Schema**:
  ```json
  {
    "email": "string (RFC 5322, lowercased)",
    "role": "member | admin"
  }
  ```
- **Success Response (`200 OK` / `201 Created`)**:
  ```json
  {
    "data": { "id": "usr_01J...", "email": "ada@example.com", "role": "member" },
    "meta": { "request_id": "req_01J..." }
  }
  ```
- **Error Envelope (`400`, `401`, `403`, `404`, `409`, `422`, `429`, `500`)**:
  ```json
  {
    "error": {
      "code": "RESOURCE_CONFLICT",
      "message": "A user with this email already exists.",
      "field_errors": [{ "field": "email", "reason": "already_registered" }],
      "request_id": "req_01J..."
    }
  }
  ```
- **UI States Required**: `loading` (skeleton matching layout), `empty` (actionable), `error` (recoverable retry), `optimistic/success`.
```

## 4. Two-Stage QA Verification Gate

Before the Orchestrator marks any feature or fix complete, it passes through two independent checks:

### Gate A — Spec & Contract Compliance
- Every acceptance criterion in `objective` is satisfied line-by-line.
- Frontend request/response types match Backend schemas (zero silent `any` casts or mismatched field names).
- No files outside `scope_files.write` were modified unintentionally.

### Gate B — Engineering Quality & Fresh Evidence
| Verification Axis | Required Fresh Proof | Rejected Substitutes |
| :--- | :--- | :--- |
| **Tests** | Full relevant test suite exits `0` with `0` failed | "Should pass", prior run before last edit |
| **Types & Lint** | `tsc --noEmit` / `mypy` / `ruff` / `eslint` exits `0` | Visual inspection alone |
| **Build** | Production build command exits `0` | Dev server running |
| **Frontend Craft** | `tools/frontend_auditor.py` reports `0` critical/slop violations | Subjective "looks clean" |
| **Security** | No hardcoded secrets, validated inputs, safe queries, auth enforced | "Internal endpoint only" |

If either gate fails, dispatch a targeted fix loop with the exact failing output (capped at 3 iterations before escalating to the user).

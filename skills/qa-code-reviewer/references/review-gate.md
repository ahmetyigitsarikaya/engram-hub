# Pre-Delivery Review Gate Matrix

| Gate | Required Fresh Evidence | Pass Condition |
| :--- | :--- | :--- |
| **Tests** | `pytest` / `vitest` / `jest` | Exit `0`, `0` failed, new code covered |
| **Static Types** | `tsc --noEmit` / `mypy` / `pyright` | Exit `0`, zero new `any` / `# type: ignore` hacks |
| **Lint** | `ruff` / `eslint` | Exit `0`, zero errors |
| **Build** | `npm run build` / `python -m compileall` | Exit `0`, clean artifacts |
| **Frontend Audit** | `python tools/frontend_auditor.py <dir>` | `0` critical AI-slop / a11y errors |
| **Diff Hygiene** | `git status` / `git diff --stat` | Zero stray temp files, zero secrets |

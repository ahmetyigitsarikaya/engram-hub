---
name: migrate-refactor
description: Measure complexity and circular dependencies first, lock behavior with characterization tests, refactor incrementally, and verify before/after metrics.
---

# Workflow: `/migrate-refactor`

1. Establish baseline metrics: run `python tools/code_quality_auditor.py .` and `python tools/architecture_dep_auditor.py .` plus the existing test suite.
2. Load `skills/testing-strategy/SKILL.md` and `skills/refactoring-clean-code/SKILL.md`.
3. Add characterization tests locking current observable behavior before modifying legacy code.
4. Apply small, behavior-preserving transformations one step at a time, re-running tests after each step.
5. Re-run quality & dependency auditors and report the measured delta.

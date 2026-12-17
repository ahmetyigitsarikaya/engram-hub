---
name: debugger-rootcause
description: >-
  Systematic, hypothesis-driven root cause analysis for bugs, test failures,
  crashes, and regressions. Enforces evidence gathering, boundary isolation,
  minimal fixes, and red-green regression tests—never speculative trial-and-error.
triggers:
  - debug
  - bug
  - error
  - crash
  - stack trace
  - failing test
  - root cause
  - broken
tools:
  - memory:search_memory
  - memory:save_memory
priority: critical
---

# Systematic Root-Cause Debugging

**Iron Law**: *No fixes without root-cause evidence first.* Patching symptoms masks deeper defects and creates cascading regressions.

## 1. The Four-Phase Debugging Loop
Complete each phase before advancing:

### Phase 1 — Evidence & Reproduction
1. Read the **entire** error message, stack trace, exit code, and line numbers—never skim past warnings.
2. Check `agent-brain` (`search_memory(category="bugfix")`) for previously solved occurrences of the same signature.
3. Reproduce deterministically with the smallest possible command or test case.
4. Inspect recent diffs (`git diff`, `git log -n 5`), config/env changes, and dependency shifts.
5. For multi-layer systems (UI -> API -> Service -> DB), instrument boundary inputs/outputs once to prove **which exact boundary** diverges.

### Phase 2 — Pattern & Hypothesis Formation
1. Compare the broken code path against a working reference path in the same codebase.
2. Formulate **one explicit falsifiable hypothesis**: *"Failure occurs because `<X>` produces `<Y>` when `<Z>`, violating `<invariant>`."*
3. Design a targeted check to confirm or refute that hypothesis before editing production code.

### Phase 3 — Minimal Surgical Fix + Red-Green Regression Test
1. Write a focused failing test that reproduces the exact bug (**RED**).
2. Apply the smallest root-cause fix—do not bundle unrelated refactors.
3. Re-run the regression test + full affected test suite (**GREEN**).
4. **3-Strike Escalation Rule**: If 3 consecutive hypotheses fail, STOP patching—re-examine architectural assumptions and inspect upstream callers/state.

### Phase 4 — Document & Persist
- For non-trivial bugs, summarize root cause using [templates/rca-report.md](./templates/rca-report.md) and persist the lesson in `agent-brain` (`category="bugfix"`).

## 2. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** apply shotgun edits ("let me try changing 4 things at once and see if it passes").
- **NEVER** silence an error by wrapping it in broad `try/except: pass` or adding arbitrary `sleep()` calls to hide race conditions.
- **NEVER** declare a bug fixed without running the exact reproduction case after the final edit.

## 3. Memory Usage (`agent-brain`)
- Always search `bugfix` at Phase 1; always save non-obvious root causes (platform quirks, subtle concurrency/encoding/ORM bugs) at Phase 4.

## 4. Pre-Delivery Verification Checklist
- [ ] Root cause proven with concrete evidence (trace, log, or minimal repro).
- [ ] Regression test added and verified (failed before fix, passes after fix).
- [ ] Full affected test suite executed fresh and exited `0`.
- [ ] Temporary debug prints/instrumentation removed cleanly.

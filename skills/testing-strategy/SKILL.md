---
name: testing-strategy
description: >-
  Architect deterministic, fast, high-confidence test suites using the Testing
  Trophy model (static analysis, unit, integration, contract, and critical-path
  E2E). Enforces AAA structure, isolated fixtures, boundary testing, and zero
  flakiness.
triggers:
  - test
  - pytest
  - vitest
  - jest
  - playwright
  - tdd
  - coverage
  - regression
tools:
  - memory:search_memory
priority: high
---

# Testing Strategy — Deterministic High-Signal Verification

Write tests that prove **user-observable behavior and contracts**, not brittle internal implementation details. A slow or flaky test suite erodes trust faster than no tests.

## 1. Testing Trophy Priorities
1. **Static Types & Linting**: Catch whole classes of bugs instantaneously before runtime.
2. **Unit Tests (Pure Logic & Edge Cases)**: Fast (<5ms each), zero network/disk, testing domain rules, parsers, state machines, and boundary inputs (empty, null, max, Unicode/TR, malformed).
3. **Integration & Contract Tests (Highest ROI)**: Exercise real SQLite/Postgres test DBs, real HTTP routers, or real MCP stdio subprocesses to prove components work together across boundaries.
4. **End-to-End (E2E) Tests**: Cover only critical revenue/auth/core journeys using semantic locators (`getByRole`, `getByLabel`, `data-testid`)—never brittle CSS class chains.

## 2. Test Anatomy & Determinism Rules
- **Arrange – Act – Assert (AAA)**: Separate setup, action, and assertions visually; test one clear behavior per test function with a descriptive name (`test_search_matches_turkish_diacritics_normalized`).
- **Hermetic Isolation**: Every test creates its own temp directory / fresh DB / isolated state (`tmp_path`, transaction rollback). Tests MUST pass in any execution order and in parallel.
- **Zero Sleep Flakiness**: Never use `time.sleep()` to wait for async events; use explicit condition polling, event hooks, or Playwright auto-waiting assertions.
- **Fake External Networks Only**: Mock third-party paid/remote APIs at the HTTP boundary; do NOT mock the module under test's own internal methods.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** assert on private method call counts when you can assert on the actual return value or persisted state.
- **NEVER** share mutable global state or hardcode local user paths (`C:\Users\...` or `~/.agent-brain/brain.db`) inside tests—always redirect via `tmp_path` or env vars.
- **NEVER** write "smoke-only" tests that call a function without meaningful assertions (`assert result is not None` alone is weak).

## 4. Memory Usage (`agent-brain`)
- Reuse proven pytest/vitest fixture factories and test harnesses stored in `snippet` / `workflow`.

## 5. Pre-Delivery Verification Checklist
- [ ] New features and bugfixes include deterministic unit + integration/regression tests.
- [ ] Boundary cases (empty, invalid, Unicode/TR, error paths) explicitly covered.
- [ ] Entire test suite runs cleanly from a fresh environment with `0` failures and `0` warnings ignored.

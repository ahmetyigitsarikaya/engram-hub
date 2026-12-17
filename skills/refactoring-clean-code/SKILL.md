---
name: refactoring-clean-code
description: >-
  Reduce cyclomatic complexity, eliminate dead code and duplication, and
  modularize legacy modules incrementally using characterization tests and
  behavior-preserving transformations.
triggers:
  - refactor
  - clean code
  - tech debt
  - simplify
  - modularize
  - dead code
  - split file
tools:
  - tools/project_scanner.py
  - memory:search_memory
priority: medium
---

# Refactoring & Clean Code Craft

Refactoring changes internal structure **without altering external observable behavior**. Never mix risky architectural rewrites with new feature changes in the same unverified sweep.

## 1. Safe Incremental Refactoring Protocol
1. **Lock Behavior First**: Before touching legacy or complex logic, ensure characterization/unit tests cover current inputs, outputs, and edge cases.
2. **Small Verifiable Steps**: Apply one structural move at a time (Extract Function, Replace Nested Conditionals with Guard Clauses, Split God Module, Introduce Parameter Object) and re-run tests after each step.
3. **Flatten Control Flow**: Prefer early returns (guard clauses) over 4-level nested `if/else` pyramids.
4. **Strangler Fig for Large Modules**: Introduce the clean new interface beside the legacy one, migrate callers incrementally, verify, and delete the obsolete code once unreferenced.
5. **Meaningful Naming & Single Responsibility**: Names should reveal domain intent (`calculate_prorated_invoice`, not `handle_data`). Functions should operate at one level of abstraction.

## 2. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** refactor code with zero tests and assume behavior is unchanged.
- **NEVER** introduce premature abstractions ("enterprise factory-of-factories" for a single implementation). Follow the Rule of Three before generalizing.
- **NEVER** leave commented-out dead code blocks ("just in case")—Git history preserves deleted code cleanly.
- **NEVER** bundle cosmetic reformatting of untouched files with functional bugfixes.

## 3. Memory Usage (`agent-brain`)
- Save clean, battle-tested utility abstractions and architectural migration patterns in `architecture` or `snippet`.

## 4. Pre-Delivery Verification Checklist
- [ ] Existing and newly added characterization tests pass `100%` before and after refactoring.
- [ ] Dead code, unused imports, and commented-out legacy blocks removed.
- [ ] Public API/contracts preserved (or breaking changes explicitly coordinated via `fullstack-integrator`).

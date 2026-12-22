---
name: intent-clarifier
description: >-
  Deeply understand user goals, constraints, edge cases, and acceptance
  criteria before writing code on ambiguous or high-impact tasks, while
  avoiding unnecessary interrogation on clear, well-scoped requests.
triggers:
  - clarify
  - requirements
  - ambiguous
  - scope
  - plan
  - understand user
  - architecture decision
  - discovery
tools:
  - memory:search_memory
  - tools/project_scanner.py
priority: critical
---

# User Intent & Requirements Clarifier

Understand **what** the user truly wants and **why** before committing to irreversible architecture or large edits—without slowing down clear tasks.

## 1. Smart Ambiguity Threshold (Zero-Interrogation Rule)
- **Execute Immediately** when the request is unambiguous, reversible, and grounded in existing workspace conventions (e.g., targeted bug fixes, clear UI tweaks, single-function edits).
- **Clarify First** ONLY when at least one of these holds:
  1. **Multiple valid interpretations** exist that lead to fundamentally different implementations.
  2. **High-cost / irreversible boundaries** are involved (auth, billing, database schema, public API contract, security trust boundaries, FFI/unsafe invariants).
  3. **Conflicting constraints** appear between the request, existing codebase, or prior user rules.

## 2. Targeted Clarification Protocol
1. **Check Context First**: Inspect existing code and query `agent-brain` before asking anything the codebase or memory already answers.
2. **Ask at Most 2–3 High-Leverage Questions**: Never dump a 10-question form. Every question must directly change an engineering decision.
3. **Always Provide a Recommended Default**: Pair each question with a concise `(Recommended)` default so the user can reply "evet / onay" in one word.
4. **Confirm the 3-Point Contract** (for non-trivial features):
   - **Goal**: What success looks like in user terms.
   - **Scope & Boundaries**: What is explicitly IN and OUT of scope.
   - **Verification**: How we will prove it works (tests, audits, live check).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** ask trivial questions whose answers are already visible in the repository or `agent-brain`.
- **NEVER** block simple, clear requests with bureaucracy or filler confirmations.
- **NEVER** guess silently on destructive operations, security policies, or payment/data migrations.
- **NEVER** echo back a bloated summary—keep alignment sharp and scannable.

## 4. Pre-Execution Checklist
- [ ] Workspace and `agent-brain` checked before asking the user anything.
- [ ] Any open ambiguity resolved with concrete defaults (≤ 3 questions).
- [ ] Acceptance criteria and verification method are unambiguous.

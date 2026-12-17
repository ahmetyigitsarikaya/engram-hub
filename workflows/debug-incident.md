---
name: debug-incident
description: Systematic incident debugging workflow: inspect logs/stack trace -> check brain bugfixes -> prove root cause -> add red-green regression test -> save bugfix to agent-brain.
---

# Workflow: `/debug-incident`

1. Load `skills/debugger-rootcause/SKILL.md` and query `search_memory(category="bugfix")` for prior matching error signatures.
2. Reproduce deterministically and instrument failing boundaries to isolate the exact root cause.
3. Write a failing regression test (**RED**), apply the minimal surgical fix, and confirm tests pass (**GREEN**).
4. Persist the non-obvious root cause and prevention rule to `agent-brain` (`category="bugfix"`).

---
name: reuse-from-brain
description: Recall a component, design system, or backend module from a previous project in agent-brain and adapt it cleanly into the current workspace.
---

# Workflow: `/reuse-from-brain`

Use this workflow when the user says *"Bring the X feature/design from Project Y into this project."*

## Steps

1. **Recall Source Project Knowledge**
   - Load `skills/memory-curator/SKILL.md`.
   - Call `recall_project(project_name="<SourceProject>", query="<feature>")` (and fallback to `search_memory` if the project name is approximate).
   - Inspect all returned `links` (`depends_on`, `pairs_with`) and fetch any required companion memories via `get_memory`.

2. **Scan Current Workspace**
   - Run `python tools/project_scanner.py .` to inspect the destination project's framework, styling system, folder conventions, and dependencies.

3. **Adapt — Never Blindly Paste**
   - Activate the matching domain skill (`frontend-craft`, `backend-architect`, `fullstack-integrator`, etc.).
   - Translate the recalled pattern into the current project's exact stack, token names, TypeScript/Python types, and directory layout.

4. **Verify Integration**
   - Run fresh typecheck, tests, build, and `frontend_auditor.py` (if UI).
   - If the adapted pattern evolved significantly, optionally link the new version back via `link_memories(..., relation="evolved_from")`.

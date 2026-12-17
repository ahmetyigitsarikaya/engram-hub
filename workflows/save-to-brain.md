---
name: save-to-brain
description: Extract, sanitize, categorize, and persist a reusable component, design system, backend module, architecture decision, or solved bugfix into agent-brain.
---

# Workflow: `/save-to-brain`

Use this workflow to capture high-signal knowledge from the current project so future projects can recall and adapt it instantly.

## Steps

1. **Identify Target Artifact**
   - Locate the files, component, module, or design token set the user wants to preserve.
   - Load `skills/memory-curator/SKILL.md`.

2. **Extract & Sanitize**
   - Run `python tools/pattern_extractor.py <file_path> --project <ProjectName>` to strip secrets, extract exported symbols, and produce a clean draft payload.
   - Review the sanitized snippet to ensure zero API keys, tokens, hardcoded internal URLs, or noisy boilerplate remain.

3. **Enrich Metadata & Save**
   - Assign the exact `category` (`frontend_pattern`, `backend_module`, `architecture`, `design_system`, `preference`, `snippet`, `bugfix`, `workflow`), bilingual `tags` (EN + TR), and a crisp 1–3 sentence `summary`.
   - Persist via MCP `save_memory` (or `python memory/memory_cli.py save ...`). Smart upsert automatically updates matching records instead of creating duplicates.

4. **Link Related Memories**
   - Check `search_memory(project_name=<ProjectName>)` for companion entries (e.g., a dark theme token file paired with a navbar component) and connect them via `link_memories` (`pairs_with`, `depends_on`, `evolved_from`).

5. **Verify Recall**
   - Run `search_memory` with a natural keyword query to confirm the saved memory ranks cleanly and report the saved ID + summary to the user.

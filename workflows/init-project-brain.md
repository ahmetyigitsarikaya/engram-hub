---
name: init-project-brain
description: Scan a repository, recommend the optimal skill profile and auditors, recall relevant past patterns from agent-brain, and initialize a baseline architecture memory entry.
---

# Workflow: `/init-project-brain`

1. Run `python tools/stack_recommender.py . --json` to detect tech stack, recommended profile, skills, auditors, and matching `brain.db` entries.
2. Review recalled cross-project memories (`recall_project` / `get_memory`) for reusable tokens, auth modules, or known pitfalls.
3. Activate the recommended profile (`python engram_cli.py profile set <profile>`) if appropriate.
4. Save a concise baseline `architecture` memory for this project via `save_memory` summarizing stack, entrypoints, and key invariants.

---
name: create-skill-and-tool
description: Author a new progressive-disclosure skill or Python stdlib tool, validate it with skill_token_auditor and security_scanner, and prepare its registry/catalog.json entry.
---

# Workflow: `/create-skill-and-tool`

1. Create `skills/<kebab-name>/SKILL.md` (<=1,500 tokens, full YAML frontmatter + `references/`) or `tools/<snake_name>.py` (using `tools/audit_schema.py`).
2. Add the skill to `orchestrator/ROUTING_INDEX.md` and appropriate `profiles/*.json`.
3. Validate with `python tools/skill_token_auditor.py . --fail-on high` and `hub/backend/security_scanner.py`.
4. Add the package entry to `registry/catalog.json` and run `validate_catalog` + unit tests.

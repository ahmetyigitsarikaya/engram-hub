---
name: memory-curator
description: >-
  Curate, structure, link, and recall high-signal cross-project knowledge in
  agent-brain (SQLite + FTS5 + memory_links). Extracts reusable components,
  design systems, architecture decisions, preferences, and solved bugfixes—and
  adapts recalled entries cleanly into new projects.
triggers:
  - remember
  - save to brain
  - recall
  - memory
  - reuse from project
  - hafiza
  - onceki proje
tools:
  - memory:save_memory
  - memory:search_memory
  - memory:get_memory
  - memory:list_memories
  - memory:recall_project
  - memory:link_memories
  - memory:update_memory
  - memory:delete_memory
  - tools/pattern_extractor.py
priority: high
---

# Memory Curator — Cross-Project Institutional Brain

Keep `agent-brain` high-signal, searchable in both Turkish and English, and free of noise. Every stored memory should save hours in a future project.

## 1. What Belongs in `agent-brain`
| Category | High-Signal Examples |
| :--- | :--- |
| `design_system` | Color token ramps, typography scales, dark/OLED theme CSS, spacing conventions |
| `frontend_pattern` | Accessible navbar/sidebar shell, data table with sorting/filtering, command palette |
| `backend_module` | JWT/cookie auth service, cursor pagination, RFC-style error handler, rate limiter |
| `architecture` | Monorepo layout, queue/worker topology, multi-tenant DB strategy |
| `preference` | User's explicit tastes (e.g., "prefers matte graphite dark themes, FastAPI + Vite") |
| `snippet` | Compact reusable utilities (retry decorator, typed fetch client, TR text normalizer) |
| `bugfix` | Non-obvious root causes (Windows path/encoding quirks, SQLite WAL locks, CORS pitfalls) |
| `workflow` | Verified multi-step checklists, CI templates, Docker Compose recipes |

## 2. Curation & Storage Workflow
1. **Sanitize Before Saving**: Use `tools/pattern_extractor.py` or manual cleanup to strip project-specific secrets, hardcoded URLs, customer names, and dead boilerplate.
2. **Write Rich Metadata**: Use a concrete `title`, 1–3 sentence `summary` explaining *when and why* to use it, bilingual searchable `tags` (e.g., `["dark-theme", "navbar", "tailwind", "tasarim"]`), clean `code_snippet`, and `source_files`. See [templates/memory-entry.json](./templates/memory-entry.json).
3. **Deduplicate & Link**: Rely on `save_memory`'s smart upsert to update evolving patterns instead of duplicating them. Connect related modules via `link_memories` (`depends_on`, `pairs_with`, `evolved_from`).

## 3. Cross-Project Recall & Adaptation Workflow
When asked *"Project X'teki şu özelliği/tasarımı getir"*:
1. Call `recall_project(project_name="X", query="<feature>")` (and follow `links` to pull companion tokens/types).
2. Inspect the current workspace (`tools/project_scanner.py`) to map framework, styling, and naming differences.
3. Adapt—never blindly paste—the recalled pattern to match the current project's dependencies, tokens, and conventions.

## 4. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** save API keys, passwords, `.env` values, tokens, or proprietary client PII into `agent-brain`.
- **NEVER** dump entire 1,000-line unedited files or raw chat logs into `content`—distill the reusable essence.
- **NEVER** create duplicate entries with slightly different titles when `update_memory` or smart upsert should enrich the existing record.

## 5. Pre-Delivery Verification Checklist
- [ ] Saved entry contains zero secrets or project-coupled hardcodes.
- [ ] `title`, `category`, `summary`, `tags`, and `code_snippet` are clean and searchable.
- [ ] Related memories connected via `link_memories` where applicable.
- [ ] Verified retrievable via `search_memory` or `recall_project`.

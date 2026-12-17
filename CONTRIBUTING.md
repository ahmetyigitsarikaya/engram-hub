# Contributing to engram-hub

Thank you for contributing to `engram-hub`. This guide covers local development, testing, and submitting new skills or tools to the Store catalog.

## 1. Local Development Setup

### Python Backend, Memory Engine & CLI Tools
```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

### Hub Frontend (Only Needed When Editing `hub/frontend/src/`)
```bash
cd hub/frontend
npm ci
npm run build
cd ../..
python tools/frontend_auditor.py hub/frontend/src --fail-on-critical
```

> End users do not need Node.js to run `python hub.py` because the pre-built production bundle is committed under `hub/frontend/dist/`. Whenever you modify `hub/frontend/src/`, rebuild `dist/` and verify `tools/frontend_auditor.py` passes with `0` critical findings.

## 2. Publishing a Skill or Tool to the Store (`registry/catalog.json`)

1. **Author your package:**
   - Skills live under `skills/<kebab-case-name>/SKILL.md` with standard YAML frontmatter (`name`, `description`, `triggers`, `tools`, `priority`) plus optional `references/` and `templates/`.
   - Python CLI tools live under `tools/<snake_case_name>.py` and should prefer Python 3.10+ standard library.
2. **Permissive license required:**
   - Only `MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `Unlicense`, `CC0-1.0`, and `CC-BY-4.0` are accepted in `registry/catalog.json`.
3. **Validate & package:**
   - Use **Settings -> Store PR Packager** in `python hub.py` (or run `hub/backend/security_scanner.py` + `validate_catalog` directly) to generate a valid `registry/catalog.json` entry and verify `0` critical security findings.
4. **Open a Pull Request against `main`:**
   - CI (`.github/workflows/validate-registry.yml` and `.github/workflows/tests.yml`) automatically validates the catalog schema, licenses, static security scan, all Python tests, and frontend build.

## 3. Code & Pull Request Standards
- Keep diffs focused and include deterministic unit tests under `tests/`.
- Never commit secrets, personal paths, `.env` files, or local `brain.db` databases.
- Follow the engineering rules in `AGENTS.md`.

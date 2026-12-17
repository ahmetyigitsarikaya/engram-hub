# engram-hub

**engram-hub** is a local-first control center for managing AI agent skills, tools, workflows, and persistent cross-project memory—currently wired for **Antigravity**.

Instead of scattering prompt rules, scripts, and MCP configs across repos, `engram-hub` keeps them in one place:

- **Persistent Brain (MCP + CLI):** Local SQLite + FTS5 memory with BM25 ranking and lightweight entity links (`depends_on`, `pairs_with`, `evolved_from`) so patterns saved in one project can be recalled in another.
- **Skill & Workflow Manager:** Modular `SKILL.md` library with progressive disclosure, active/passive toggles, an inline editor, and multi-agent workflows.
- **Zero-Git Store & Updater:** Browse, install, and update skills, tools, MCP servers, and bundles straight from GitHub releases, folders, or raw URLs—no local `git` installation required.
- **Pre-Install Security Scan:** Static checks for prompt injection, hidden Unicode characters, and risky Python AST patterns before third-party packages are installed.
- **Local Web UI & MCP Playground:** Runs on `127.0.0.1` with session token protection, letting you search memory, inspect link graphs, run auditors, and test stdio MCP servers live.

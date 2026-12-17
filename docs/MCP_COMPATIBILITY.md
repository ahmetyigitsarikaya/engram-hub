# MCP Protocol Compatibility Contract (`agent-brain-mcp`)

`memory/mcp_server.py` implements a standalone, zero-dependency **Model Context Protocol (MCP)** server over **stdio JSON-RPC 2.0**.

## 1. Advertised Protocol Versions

| Protocol Version | Status | Transport | Notes |
| :--- | :--- | :--- | :--- |
| `2025-03-26` | **Supported (Primary)** | stdio JSON-RPC 2.0 | Default negotiated version for Antigravity, Claude Code, and Cursor. |
| `2024-11-05` | **Supported (Legacy)** | stdio JSON-RPC 2.0 | Full backward compatibility for older MCP clients. |
| `2026-07-28` | **Planned (Future)** | Stateless core | Tracked for v3.x once major IDE hosts ship native `2026-07-28` client support; current clients continue to negotiate `2025-03-26` cleanly. |

## 2. Wire & Envelope Discipline

- **`stdout` Purity:** `stdout` is strictly reserved for newline-delimited JSON-RPC 2.0 payloads. All diagnostics and errors are emitted to `stderr`.
- **Envelope Validation (`MCP-02`):** Non-object frames, missing/invalid `jsonrpc: "2.0"`, or non-string `method` return `-32600` (`Invalid Request`). Invalid `params` or `tools/call` arguments return `-32602` (`Invalid params`). Unrecognized methods/tools return `-32601`.
- **Notifications:** Requests without an `id` whose method starts with `notifications/` produce no response frame.

## 3. Tool Risk Annotations (`MCP-03`)

Every tool returned by `tools/list` declares MCP `annotations`:

| Classification | Tools | `readOnlyHint` | `destructiveHint` | `openWorldHint` |
| :--- | :--- | :---: | :---: | :---: |
| **Read-Only** | `search_memory`, `get_memory`, `list_memories`, `recall_project`, `recommend_stack`, `run_auditor`, `list_skills`, `get_skill_routing`, `get_audit_history` | `true` | `false` | `false` |
| **Mutating (Upsert/Update)** | `save_memory`, `link_memories`, `update_memory` | `false` | `false` | `false` |
| **Destructive** | `delete_memory` | `false` | `true` | `false` |

## 4. Filesystem Boundaries (`MCP-04` / `SEC-08`)

- Filesystem-capable tools (`recommend_stack`, `run_auditor`) resolve symlinks and unconditionally block sensitive credential/system directories (`.ssh`, `.aws`, `.gnupg`, `.kube`, `/etc`, `/proc`, `/sys`).
- Set `ENGRAM_ALLOWED_ROOTS` (OS path-separated list) in `mcp_config.json` to confine filesystem tools strictly to approved project roots.

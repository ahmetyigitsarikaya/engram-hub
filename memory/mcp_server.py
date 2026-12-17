#!/usr/bin/env python3
"""
Standalone Stdio JSON-RPC 2.0 MCP Server for AiSkillSet (agent-brain).

Protocol: Model Context Protocol (2025-03-26 / 2024-11-05 compatible).
STRICT STDIO DISCIPLINE:
- stdout carries ONLY newline-delimited JSON-RPC 2.0 frames.
- All logs, warnings, and errors are written exclusively to stderr.
"""

from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory.brain_store import VALID_CATEGORIES, VALID_RELATIONS, BrainStore

def _read_canonical_version() -> str:
    vf = REPO_ROOT / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "2.2.1"


SERVER_INFO = {
    "name": "agent-brain-mcp",
    "version": _read_canonical_version(),
}
SUPPORTED_PROTOCOLS = ("2025-03-26", "2024-11-05")

TOOLS_SPEC: List[Dict[str, Any]] = [
    {
        "name": "save_memory",
        "description": (
            "Save or smart-upsert a reusable pattern, architecture decision, design system, "
            "user preference, or solved bugfix into persistent cross-project memory."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_name": {"type": "string", "description": "Source project name"},
                "title": {"type": "string", "description": "Concise descriptive title"},
                "category": {
                    "type": "string",
                    "enum": list(VALID_CATEGORIES),
                    "description": "Memory category",
                },
                "summary": {"type": "string", "description": "1-3 sentence executive summary"},
                "content": {"type": "string", "description": "Detailed explanation, rules, or decisions"},
                "code_snippet": {"type": "string", "description": "Clean reusable code snippet"},
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Searchable tags",
                },
                "source_files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Relevant file paths in the source project",
                },
                "deduplicate": {
                    "type": "boolean",
                    "default": True,
                    "description": "Upsert when a matching entry exists in the same project",
                },
            },
            "required": ["project_name", "title", "category"],
        },
    },
    {
        "name": "search_memory",
        "description": (
            "Search persistent memory with BM25 FTS5 ranking, Turkish/English normalization, "
            "partial word matching, and optional project/category/tag filters."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords (TR or EN, partial matches supported)"},
                "project_name": {"type": "string", "description": "Optional project filter"},
                "category": {"type": "string", "enum": list(VALID_CATEGORIES)},
                "tags": {"type": "array", "items": {"type": "string"}},
                "limit": {"type": "integer", "default": 10, "minimum": 1, "maximum": 100},
                "include_content": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "get_memory",
        "description": "Retrieve full details, code snippet, and knowledge-graph links for a memory ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "memory_id": {"type": "integer", "description": "Numeric memory ID"},
            },
            "required": ["memory_id"],
        },
    },
    {
        "name": "list_memories",
        "description": "List saved memories with compact summaries, optionally filtered by project, category, or tag.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_name": {"type": "string"},
                "category": {"type": "string", "enum": list(VALID_CATEGORIES)},
                "tag": {"type": "string"},
                "limit": {"type": "integer", "default": 50, "minimum": 1, "maximum": 200},
                "offset": {"type": "integer", "default": 0, "minimum": 0},
            },
        },
    },
    {
        "name": "recall_project",
        "description": (
            "Cross-project recall: retrieve full patterns, components, design tokens, and linked "
            "memories from a named project to adapt into the current project."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_name": {"type": "string", "description": "Project name to recall from"},
                "query": {"type": "string", "description": "Optional sub-topic query within the project"},
                "category": {"type": "string", "enum": list(VALID_CATEGORIES)},
                "limit": {"type": "integer", "default": 20, "minimum": 1, "maximum": 100},
            },
            "required": ["project_name"],
        },
    },
    {
        "name": "link_memories",
        "description": "Link two memory entries in the knowledge graph (e.g., depends_on, pairs_with, evolved_from).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_id": {"type": "integer"},
                "target_id": {"type": "integer"},
                "relation": {
                    "type": "string",
                    "enum": list(VALID_RELATIONS),
                    "default": "related_to",
                },
                "note": {"type": "string", "default": ""},
            },
            "required": ["source_id", "target_id"],
        },
    },
    {
        "name": "update_memory",
        "description": "Update fields on an existing memory entry by ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "memory_id": {"type": "integer"},
                "project_name": {"type": "string"},
                "title": {"type": "string"},
                "category": {"type": "string", "enum": list(VALID_CATEGORIES)},
                "summary": {"type": "string"},
                "content": {"type": "string"},
                "code_snippet": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "source_files": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["memory_id"],
        },
    },
    {
        "name": "delete_memory",
        "description": "Permanently delete a memory entry (and cascade its graph links) by ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "memory_id": {"type": "integer"},
            },
            "required": ["memory_id"],
        },
    },
    {
        "name": "recommend_stack",
        "description": "Analyze a local project directory and recommend the best engram-hub profile, skills, auditors, and matching brain memories.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_path": {"type": "string", "description": "Local project directory path"},
            },
            "required": ["target_path"],
        },
    },
    {
        "name": "run_auditor",
        "description": "Run built-in static multi-language auditors (secret, SAST, quality, SQL, API, infra, a11y, license) safely in-process without shell execution.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_path": {"type": "string", "description": "Local directory or file to audit"},
                "mode": {"type": "string", "enum": ["quick", "full"], "default": "quick"},
                "only": {"type": "array", "items": {"type": "string"}},
                "record": {"type": "boolean", "default": False},
            },
            "required": ["target_path"],
        },
    },
    {
        "name": "list_skills",
        "description": "List all installed engram-hub skills with approximate token counts and health status.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_skill_routing",
        "description": "Query engram-hub's full skill routing index (orchestrator/ROUTING_INDEX.md) by language, framework, or keyword.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "default": ""},
            },
        },
    },
    {
        "name": "get_audit_history",
        "description": "Retrieve historical audit scores and summaries recorded in brain.db (audit_runs).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_name": {"type": "string"},
                "limit": {"type": "integer", "default": 20, "minimum": 1, "maximum": 100},
            },
        },
    },
]


_READONLY_TOOLS = {
    "search_memory",
    "get_memory",
    "list_memories",
    "recall_project",
    "recommend_stack",
    "run_auditor",
    "list_skills",
    "get_skill_routing",
    "get_audit_history",
}
_DESTRUCTIVE_TOOLS = {"delete_memory"}
for _tool in TOOLS_SPEC:
    _tname = _tool["name"]
    _is_ro = _tname in _READONLY_TOOLS
    _is_dest = _tname in _DESTRUCTIVE_TOOLS
    _tool["annotations"] = {
        "readOnlyHint": _is_ro,
        "destructiveHint": _is_dest,
        "idempotentHint": _is_ro or _tname in {"save_memory", "link_memories"},
        "openWorldHint": False,
    }


def _log(msg: str) -> None:
    sys.stderr.write(f"[agent-brain-mcp] {msg}\n")
    sys.stderr.flush()


def _send(payload: Dict[str, Any]) -> None:
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def _error_response(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


_SENSITIVE_DIR_NAMES = {".ssh", ".aws", ".gnupg", ".kube", ".azure", ".gcloud"}


def _validate_target_path(raw_path: str) -> Path:
    import os as _os

    if not raw_path or not isinstance(raw_path, str):
        raise ValueError("Target path must be a non-empty string.")
    p = Path(raw_path).expanduser().resolve()
    if not p.exists():
        raise ValueError(f"Target path does not exist: {p}")

    # SEC-08: Block sensitive credential/system directories
    home = Path.home().resolve()
    for part in p.parts:
        if part.lower() in _SENSITIVE_DIR_NAMES:
            raise ValueError(f"Access to sensitive directory '{part}' is blocked.")
    for blocked in (Path("/etc"), Path("/proc"), Path("/sys"), home / ".ssh", home / ".aws"):
        try:
            b_res = blocked.resolve()
            if p == b_res or p.is_relative_to(b_res):
                raise ValueError(f"Access to restricted path '{p}' is blocked.")
        except OSError:
            continue

    allow_env = _os.environ.get("ENGRAM_ALLOWED_ROOTS", "").strip()
    if allow_env:
        allowed = [Path(r.strip()).expanduser().resolve() for r in allow_env.split(_os.pathsep) if r.strip()]
        if allowed and not any(p == root or p.is_relative_to(root) for root in allowed):
            raise ValueError(f"Path `{p}` is outside ENGRAM_ALLOWED_ROOTS boundary.")
    return p


def _dispatch_tool(store: BrainStore, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "save_memory":
        result = store.save_memory(
            project_name=args["project_name"],
            title=args["title"],
            category=args["category"],
            summary=args.get("summary", ""),
            content=args.get("content", ""),
            code_snippet=args.get("code_snippet", ""),
            tags=args.get("tags"),
            source_files=args.get("source_files"),
            deduplicate=bool(args.get("deduplicate", True)),
        )
    elif name == "search_memory":
        result = store.search_memory(
            query=args.get("query", ""),
            project_name=args.get("project_name"),
            category=args.get("category"),
            tags=args.get("tags"),
            limit=int(args.get("limit", 10)),
            include_content=bool(args.get("include_content", False)),
        )
    elif name == "get_memory":
        result = store.get_memory(int(args["memory_id"]))
        if result is None:
            return {
                "content": [{"type": "text", "text": f"Memory #{args['memory_id']} not found."}],
                "isError": True,
            }
    elif name == "list_memories":
        result = store.list_memories(
            project_name=args.get("project_name"),
            category=args.get("category"),
            tag=args.get("tag"),
            limit=int(args.get("limit", 50)),
            offset=int(args.get("offset", 0)),
        )
    elif name == "recall_project":
        result = store.recall_project(
            project_name=args["project_name"],
            query=args.get("query"),
            category=args.get("category"),
            limit=int(args.get("limit", 20)),
        )
    elif name == "link_memories":
        result = store.link_memories(
            source_id=int(args["source_id"]),
            target_id=int(args["target_id"]),
            relation=args.get("relation", "related_to"),
            note=args.get("note", ""),
        )
    elif name == "update_memory":
        result = store.update_memory(
            memory_id=int(args["memory_id"]),
            project_name=args.get("project_name"),
            title=args.get("title"),
            category=args.get("category"),
            summary=args.get("summary"),
            content=args.get("content"),
            code_snippet=args.get("code_snippet"),
            tags=args.get("tags"),
            source_files=args.get("source_files"),
        )
        if result is None:
            return {
                "content": [{"type": "text", "text": f"Memory #{args['memory_id']} not found."}],
                "isError": True,
            }
    elif name == "delete_memory":
        deleted = store.delete_memory(int(args["memory_id"]))
        result = {"deleted": deleted, "memory_id": int(args["memory_id"])}
    elif name == "recommend_stack":
        from tools.stack_recommender import recommend_stack

        target = _validate_target_path(args["target_path"])
        result = recommend_stack(target, repo_root=REPO_ROOT, db_path=store.db_path)
    elif name == "run_auditor":
        from tools.audit_runner import run_audit

        target = _validate_target_path(args["target_path"])
        result = run_audit(
            target,
            mode=str(args.get("mode", "quick")),
            only=args.get("only"),
            run_external=False,
            record_db_path=store.db_path if args.get("record") else None,
        )
    elif name == "list_skills":
        from tools.skill_token_auditor import audit_skills

        rep = audit_skills(REPO_ROOT)
        result = {"count": rep["skills_audited"], "skills": rep["skills"]}
    elif name == "get_skill_routing":
        routing_file = REPO_ROOT / "orchestrator" / "ROUTING_INDEX.md"
        txt = routing_file.read_text(encoding="utf-8", errors="replace") if routing_file.exists() else ""
        q = str(args.get("query", "")).strip().lower()
        if q:
            matched = [ln for ln in txt.splitlines() if q in ln.lower()]
            result = {"query": q, "matches": matched[:40]}
        else:
            result = {"routing_index": txt[:12000]}
    elif name == "get_audit_history":
        result = store.get_audit_history(
            project_name=args.get("project_name"),
            limit=int(args.get("limit", 20)),
        )
    else:
        raise KeyError(f"Unknown tool: {name}")

    return {
        "content": [
            {"type": "text", "text": json.dumps(result, indent=2, ensure_ascii=False)}
        ],
        "isError": False,
    }


def handle_message(store: BrainStore, msg: Any) -> Optional[Dict[str, Any]]:
    # MCP-02: Strict JSON-RPC 2.0 envelope validation
    if not isinstance(msg, dict):
        return _error_response(None, -32600, "Invalid Request: message must be a JSON object.")
    req_id = msg.get("id")
    if msg.get("jsonrpc") != "2.0":
        return _error_response(req_id, -32600, "Invalid Request: 'jsonrpc' must be '2.0'.")
    method = msg.get("method")
    if not isinstance(method, str) or not method.strip():
        return _error_response(req_id, -32600, "Invalid Request: 'method' must be a non-empty string.")
    raw_params = msg.get("params")
    if raw_params is not None and not isinstance(raw_params, dict):
        return _error_response(req_id, -32602, "Invalid params: 'params' must be an object.")
    params = raw_params or {}

    # Notifications carry no id and expect no response
    if req_id is None and method.startswith("notifications/"):
        return None

    if method == "initialize":
        requested = params.get("protocolVersion", SUPPORTED_PROTOCOLS[0])
        negotiated = requested if requested in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": negotiated,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}

    if method == "tools/call":
        tool_name = params.get("name")
        tool_args = params.get("arguments")
        if not isinstance(tool_name, str) or not tool_name.strip():
            return _error_response(req_id, -32602, "Invalid params: 'name' must be a non-empty string.")
        if tool_args is None:
            tool_args = {}
        if not isinstance(tool_args, dict):
            return _error_response(req_id, -32602, "Invalid params: 'arguments' must be an object.")
        try:
            call_result = _dispatch_tool(store, tool_name, tool_args)
            return {"jsonrpc": "2.0", "id": req_id, "result": call_result}
        except KeyError as exc:
            return _error_response(req_id, -32601, str(exc))
        except Exception as exc:
            _log(f"Tool error in {tool_name}: {exc}")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }

    if req_id is None:
        return None
    return _error_response(req_id, -32601, f"Method not found: {method}")


def run_server(db_path: Optional[str] = None) -> None:
    # Force UTF-8 on stdio streams regardless of Windows ANSI/OEM codepage
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace" if stream is sys.stderr else "strict")
            except Exception:
                pass

    store = BrainStore(db_path)
    _log(f"Ready on stdio (db={store.db_path})")
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            _log(f"Invalid JSON input: {exc}")
            _send(_error_response(None, -32700, f"Parse error: {exc}"))
            continue
        try:
            resp = handle_message(store, msg)
            if resp is not None:
                _send(resp)
        except Exception as exc:
            _log(f"Unhandled error: {exc}\n{traceback.format_exc()}")
            if msg.get("id") is not None:
                _send(_error_response(msg["id"], -32603, f"Internal error: {exc}"))


if __name__ == "__main__":
    db_arg = sys.argv[1] if len(sys.argv) > 1 else None
    run_server(db_arg)

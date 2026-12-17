#!/usr/bin/env python3
"""
System Overview, Sync, Updates, MCP Studio, Tool Runners & Config Routes
(`hub/backend/routes_system.py`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from hub.backend.github_engine import (
    check_github_release,
    list_rollback_snapshots,
    load_hub_config,
    perform_self_update,
    rollback_from_snapshot,
    save_hub_config,
)
from hub.backend.hub_deps import get_brain_store, require_hub_token, resolve_mcp_config_path
from installer_core import (
    discover_repo_skills,
    discover_repo_workflows,
    install_or_reconfigure,
    load_install_state,
    read_json_safe,
    read_repo_version,
    run_doctor,
    write_json_clean,
)
from tools.frontend_auditor import audit_target
from tools.path_policy import validate_workspace_path
from tools.project_scanner import scan_project

router = APIRouter(dependencies=[Depends(require_hub_token)])

_SECRET_ENV_RE = re.compile(r"(?i)(token|secret|key|password|passwd|auth|credential)")
_REDACTED_SENTINEL = "__REDACTED__"


def _mask_mcp_servers(servers: Dict[str, Any]) -> Dict[str, Any]:
    """Redact secret-like environment variable values from MCP config responses (API-02)."""
    masked: Dict[str, Any] = {}
    for sid, entry in (servers or {}).items():
        if not isinstance(entry, dict):
            masked[sid] = entry
            continue
        item = dict(entry)
        raw_env = entry.get("env")
        if isinstance(raw_env, dict):
            item["env"] = {
                k: (_REDACTED_SENTINEL if _SECRET_ENV_RE.search(str(k)) and str(v) else v)
                for k, v in raw_env.items()
            }
        masked[sid] = item
    return masked


class McpServerUpsertRequest(BaseModel):
    id: str
    command: str
    args: List[str] = Field(default_factory=list)
    env: Dict[str, str] = Field(default_factory=dict)


class McpPlaygroundRequest(BaseModel):
    server_id: str
    action: str = Field(default="tools/list", pattern="^(initialize|tools/list|tools/call)$")
    tool_name: Optional[str] = None
    arguments: Dict[str, Any] = Field(default_factory=dict)


class ToolRunPathRequest(BaseModel):
    target_path: str
    max_depth: int = 3


class HubConfigUpdateRequest(BaseModel):
    github_repo: Optional[str] = None
    branch: Optional[str] = None
    github_token: Optional[str] = None
    extra_registries: Optional[List[str]] = None


class RollbackRequest(BaseModel):
    snapshot_name: str


def _run_mcp_playground(
    server_cfg: Dict[str, Any],
    action: str,
    tool_name: Optional[str],
    arguments: Dict[str, Any],
) -> Dict[str, Any]:
    cmd = server_cfg.get("command")
    args = list(server_cfg.get("args") or [])
    if not cmd:
        raise ValueError("Selected MCP server has no `command` configured (only stdio servers are testable here).")

    env = os.environ.copy()
    for k, v in (server_cfg.get("env") or {}).items():
        env[str(k)] = str(v)
    env.setdefault("PYTHONUTF8", "1")

    frames: List[Dict[str, Any]] = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "aiskillset-hub-playground", "version": "1.0.0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
    ]
    target_id = 1
    if action == "tools/list":
        target_id = 2
        frames.append({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    elif action == "tools/call":
        if not tool_name:
            raise ValueError("`tool_name` is required for `tools/call`.")
        target_id = 2
        frames.append({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        })

    payload = ("\n".join(json.dumps(f, ensure_ascii=False) for f in frames) + "\n").encode("utf-8")
    t0 = time.perf_counter()
    proc = subprocess.run([cmd, *args], input=payload, env=env, capture_output=True, timeout=20)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    stdout_text = proc.stdout.decode("utf-8", errors="replace")
    stderr_text = proc.stderr.decode("utf-8", errors="replace")

    parsed_replies: Dict[Any, Any] = {}
    for ln in (ln for ln in stdout_text.splitlines() if ln.strip()):
        try:
            obj = json.loads(ln)
            parsed_replies[obj.get("id")] = obj
        except json.JSONDecodeError:
            pass

    return {
        "ok": proc.returncode == 0 and target_id in parsed_replies,
        "latency_ms": elapsed_ms,
        "exit_code": proc.returncode,
        "initialize": parsed_replies.get(1),
        "response": parsed_replies.get(target_id),
        "stderr": stderr_text[-1500:],
    }


@router.get("/api/overview")
def api_overview(request: Request) -> Dict[str, Any]:
    root, home_dir = request.app.state.repo_root, request.app.state.home_dir
    state = load_install_state(home_dir)
    brain_stats = get_brain_store(request).stats()
    skills = discover_repo_skills(root)
    disabled = set(state.get("disabled_skills", [])) if state else set()
    workflows = discover_repo_workflows(root)
    tools_list = (
        sorted(f.stem for f in (root / "tools").glob("*.py") if f.name != "__init__.py")
        if (root / "tools").exists()
        else []
    )
    mcp_path = resolve_mcp_config_path(home_dir)
    mcp_servers = (read_json_safe(mcp_path).get("mcpServers") or {}) if mcp_path.exists() else {}
    return {
        "version": read_repo_version(root),
        "repo_root": str(root),
        "antigravity_installed": state is not None,
        "install_state": state,
        "counts": {
            "skills_total": len(skills),
            "skills_active": len([s for s in skills if s not in disabled]),
            "workflows": len(workflows),
            "tools": len(tools_list),
            "mcp_servers": len(mcp_servers),
            "memories": brain_stats["total_memories"],
            "links": brain_stats["total_links"],
        },
        "brain_stats": brain_stats,
    }


@router.post("/api/actions/doctor")
def api_doctor(request: Request) -> Dict[str, Any]:
    return run_doctor(request.app.state.repo_root, home_dir=request.app.state.home_dir)


@router.post("/api/actions/sync")
def api_sync(request: Request) -> Dict[str, Any]:
    root, home_dir = request.app.state.repo_root, request.app.state.home_dir
    prev = load_install_state(home_dir)
    res = install_or_reconfigure(
        root,
        mode=prev.get("mode", "register") if prev else "register",
        use_venv=bool(prev.get("use_venv", False)) if prev else False,
        brain_db_path=prev.get("brain_db_path") if prev else None,
        antigravity_paths=prev.get("antigravity_paths") if prev else None,
        home_dir=home_dir,
        previous_state=prev,
        disabled_skills=prev.get("disabled_skills", []) if prev else [],
    )
    doc = run_doctor(root, home_dir=home_dir)
    return {"ok": doc["ok"], "state": res["state"], "doctor": doc}


@router.get("/api/updates/check")
def api_updates_check(request: Request) -> Dict[str, Any]:
    root, home_dir = request.app.state.repo_root, request.app.state.home_dir
    return {
        "release": check_github_release(root, home_dir=home_dir),
        "snapshots": list_rollback_snapshots(home_dir=home_dir),
    }


@router.post("/api/updates/apply")
def api_updates_apply(request: Request, dry_run: bool = False) -> Dict[str, Any]:
    try:
        return perform_self_update(request.app.state.repo_root, home_dir=request.app.state.home_dir, dry_run=dry_run)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "UPDATE_FAILED", "message": str(exc)})


@router.post("/api/updates/rollback")
def api_updates_rollback(req: RollbackRequest, request: Request) -> Dict[str, Any]:
    try:
        return rollback_from_snapshot(request.app.state.repo_root, req.snapshot_name, home_dir=request.app.state.home_dir)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "ROLLBACK_FAILED", "message": str(exc)})


@router.get("/api/mcp/servers")
def api_list_mcp_servers(request: Request) -> Dict[str, Any]:
    mcp_path = resolve_mcp_config_path(request.app.state.home_dir)
    data = read_json_safe(mcp_path) if mcp_path.exists() else {}
    return {"mcp_config_path": str(mcp_path), "servers": _mask_mcp_servers(data.get("mcpServers") or {})}


@router.post("/api/mcp/servers")
def api_upsert_mcp_server(req: McpServerUpsertRequest, request: Request) -> Dict[str, Any]:
    mcp_path = resolve_mcp_config_path(request.app.state.home_dir)
    data = read_json_safe(mcp_path) if mcp_path.exists() else {}
    servers = data.setdefault("mcpServers", {})
    existing_env = dict((servers.get(req.id) or {}).get("env") or {})
    entry: Dict[str, Any] = {"command": req.command, "args": req.args}
    if req.env:
        entry["env"] = {
            k: (str(existing_env[k]) if v == _REDACTED_SENTINEL and k in existing_env else str(v))
            for k, v in req.env.items()
        }
    servers[req.id] = entry
    write_json_clean(mcp_path, data, create_backup=True)
    return {"ok": True, "id": req.id, "servers": _mask_mcp_servers(servers)}


@router.delete("/api/mcp/servers/{server_id}")
def api_delete_mcp_server(server_id: str, request: Request) -> Dict[str, Any]:
    mcp_path = resolve_mcp_config_path(request.app.state.home_dir)
    data = read_json_safe(mcp_path) if mcp_path.exists() else {}
    servers = data.get("mcpServers") or {}
    if server_id not in servers:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Server '{server_id}' not found."})
    del servers[server_id]
    write_json_clean(mcp_path, data, create_backup=True)
    return {"ok": True, "deleted": server_id}


@router.post("/api/mcp/playground")
def api_mcp_playground(req: McpPlaygroundRequest, request: Request) -> Dict[str, Any]:
    mcp_path = resolve_mcp_config_path(request.app.state.home_dir)
    servers = (read_json_safe(mcp_path).get("mcpServers") or {}) if mcp_path.exists() else {}
    srv = servers.get(req.server_id)
    if not srv:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"MCP server '{req.server_id}' not configured."})
    try:
        return _run_mcp_playground(srv, req.action, req.tool_name, req.arguments)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "PLAYGROUND_ERROR", "message": str(exc)})


@router.post("/api/tools/run/project-scanner")
def api_run_project_scanner(req: ToolRunPathRequest) -> Dict[str, Any]:
    try:
        safe_path = validate_workspace_path(req.target_path, must_exist=True)
        return scan_project(safe_path, max_depth=max(1, min(6, req.max_depth)))
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "SCAN_ERROR", "message": str(exc)})


@router.post("/api/tools/run/frontend-auditor")
def api_run_frontend_auditor(req: ToolRunPathRequest) -> Dict[str, Any]:
    try:
        safe_path = validate_workspace_path(req.target_path, must_exist=True)
        return audit_target(safe_path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "AUDIT_ERROR", "message": str(exc)})


@router.get("/api/config")
def api_get_config(request: Request) -> Dict[str, Any]:
    cfg = load_hub_config(request.app.state.repo_root, home_dir=request.app.state.home_dir)
    masked = dict(cfg)
    masked["has_github_token"] = bool((cfg.get("github_token") or "").strip())
    masked["github_token"] = ""
    return masked


@router.put("/api/config")
def api_put_config(req: HubConfigUpdateRequest, request: Request) -> Dict[str, Any]:
    updates: Dict[str, Any] = {}
    if req.github_repo is not None:
        updates["github_repo"] = req.github_repo.strip()
    if req.branch is not None:
        updates["branch"] = req.branch.strip() or "main"
    if req.extra_registries is not None:
        updates["extra_registries"] = [u.strip() for u in req.extra_registries if u.strip()]
    if req.github_token is not None and req.github_token != "__UNCHANGED__":
        updates["github_token"] = req.github_token.strip()
    saved = save_hub_config(request.app.state.repo_root, updates, home_dir=request.app.state.home_dir)
    masked = dict(saved)
    masked["has_github_token"] = bool((saved.get("github_token") or "").strip())
    masked["github_token"] = ""
    return masked

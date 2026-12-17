#!/usr/bin/env python3
"""
AiSkillSet Local Hub FastAPI Backend.

Security Hardening:
- Designed to bind strictly on 127.0.0.1.
- Enforces Host header allowlist (blocks DNS rebinding).
- Enforces Origin header allowlist (blocks cross-origin CSRF).
- Enforces per-session cryptographic X-Hub-Token (constant-time hmac compare)
  on every /api/* endpoint except /api/health.
- Injects session token into served index.html via <meta name="hub-token">
  so same-origin frontend authenticates automatically with zero token-in-URL leaks.
"""

from __future__ import annotations

import base64
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

REPO_ROOT_DEFAULT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from hub.backend.github_engine import (
    check_github_release,
    list_rollback_snapshots,
    load_hub_config,
    perform_self_update,
    rollback_from_snapshot,
    save_hub_config,
    stage_package_from_url,
)
from hub.backend.registry_service import (
    StagingManager,
    build_store_pr_bundle,
    create_new_skill,
    install_mcp_from_catalog,
    load_merged_catalog,
    toggle_skill_enabled,
    uninstall_package,
)
from hub.backend.security_scanner import scan_package
from installer_core import (
    AntigravityAdapter,
    discover_profiles,
    discover_repo_skills,
    discover_repo_workflows,
    get_brain_dir,
    install_or_reconfigure,
    load_install_state,
    read_json_safe,
    read_repo_version,
    run_doctor,
    update_installation,
    write_json_clean,
)
from memory.brain_store import BrainStore
from tools.audit_runner import BUILTIN_AUDITORS, run_audit
from tools.audit_schema import emit_report
from tools.frontend_auditor import audit_target
from tools.git_hooks import install_pre_commit_hook, uninstall_pre_commit_hook
from tools.ide_exporter import export_for_ide
from tools.project_scanner import scan_project
from tools.skill_token_auditor import audit_skills
from tools.stack_recommender import recommend_stack


# ---------------------------------------------------------------------------
# Request DTO Schemas
# ---------------------------------------------------------------------------


class StageUrlRequest(BaseModel):
    url: str
    package_id: str = ""
    package_type: str = Field(default="skill", pattern="^(skill|tool|workflow)$")
    subpath: str = ""


class CommitStageRequest(BaseModel):
    override_id: Optional[str] = None
    override_type: Optional[str] = None
    allow_high_risk: bool = False


class CatalogInstallRequest(BaseModel):
    confirm: bool = False
    allow_high_risk: bool = False
    custom_env: Optional[Dict[str, str]] = None


class SkillToggleRequest(BaseModel):
    enabled: bool


class SkillSaveRequest(BaseModel):
    content: str


class CreateSkillRequest(BaseModel):
    name: str
    description: str
    triggers: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)
    priority: str = Field(default="medium", pattern="^(critical|high|medium|low)$")
    rules_markdown: str = ""
    anti_patterns: str = ""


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


class MemoryCreateRequest(BaseModel):
    project_name: str
    title: str
    category: str
    summary: str = ""
    content: str = ""
    code_snippet: str = ""
    tags: List[str] = Field(default_factory=list)
    source_files: List[str] = Field(default_factory=list)
    deduplicate: bool = True


class MemoryUpdateRequest(BaseModel):
    project_name: Optional[str] = None
    title: Optional[str] = None
    category: Optional[str] = None
    summary: Optional[str] = None
    content: Optional[str] = None
    code_snippet: Optional[str] = None
    tags: Optional[List[str]] = None
    source_files: Optional[List[str]] = None


class MemoryLinkRequest(BaseModel):
    source_id: int
    target_id: int
    relation: str = "related_to"
    note: str = ""


class HubConfigUpdateRequest(BaseModel):
    github_repo: Optional[str] = None
    branch: Optional[str] = None
    github_token: Optional[str] = None
    extra_registries: Optional[List[str]] = None


class RollbackRequest(BaseModel):
    snapshot_name: str


class PackagerExportRequest(BaseModel):
    pkg_id: str
    pkg_type: str = Field(pattern="^(skill|tool)$")
    author: str = "Community"
    license_id: str = "MIT"
    github_repo: str = "ahmetyigitsarikaya/engram-hub"
    description: str = ""
    tags: List[str] = Field(default_factory=list)


class AuditRunRequest(BaseModel):
    target_path: str
    mode: str = Field(default="quick", pattern="^(quick|full)$")
    only: Optional[List[str]] = None
    record: bool = True
    export_format: str = Field(default="json", pattern="^(json|markdown|sarif)$")


class ProfileActivateRequest(BaseModel):
    profile: str


class IdeExportRequest(BaseModel):
    target_path: str
    ide: str = Field(pattern="^(cursor|claude|agents)$")
    profile: str = "all"


class HookManageRequest(BaseModel):
    target_path: str
    action: str = Field(pattern="^(install|uninstall)$")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _resolve_brain_db(home_dir: Optional[Path]) -> Path:
    state = load_install_state(home_dir)
    if state and state.get("brain_db_path"):
        return Path(state["brain_db_path"]).expanduser().resolve()
    return (get_brain_dir(home_dir) / "brain.db").resolve()


def _resolve_mcp_config_path(home_dir: Optional[Path]) -> Path:
    state = load_install_state(home_dir)
    if state and state.get("antigravity_paths", {}).get("mcp_config"):
        return Path(state["antigravity_paths"]["mcp_config"]).expanduser().resolve()
    return Path(AntigravityAdapter.detect_paths(home_dir)["mcp_config"]).resolve()


def _parse_skill_frontmatter(text: str) -> Dict[str, Any]:
    meta: Dict[str, Any] = {"name": "", "description": "", "priority": "medium", "triggers": []}
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return meta
    block = m.group(1)
    name_m = re.search(r"^name\s*:\s*(.+)$", block, re.MULTILINE)
    if name_m:
        meta["name"] = name_m.group(1).strip().strip("\"'")
    pri_m = re.search(r"^priority\s*:\s*(.+)$", block, re.MULTILINE)
    if pri_m:
        meta["priority"] = pri_m.group(1).strip().strip("\"'")
    desc_m = re.search(r"^description\s*:\s*(?:>-\s*\n)?((?:[ \t]+.+\n?)+|.+)$", block, re.MULTILINE)
    if desc_m:
        meta["description"] = re.sub(r"\s+", " ", desc_m.group(1)).strip().strip("\"'")
    in_trig = False
    for ln in block.splitlines():
        if re.match(r"^triggers\s*:", ln):
            in_trig = True
        elif in_trig and ln.strip().startswith("-"):
            meta["triggers"].append(ln.strip().lstrip("-").strip())
        elif not ln.startswith(" ") and ":" in ln:
            in_trig = False
    return meta


def _run_mcp_playground(server_cfg: Dict[str, Any], action: str, tool_name: Optional[str], arguments: Dict[str, Any]) -> Dict[str, Any]:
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
        frames.append(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            }
        )

    payload = ("\n".join(json.dumps(f, ensure_ascii=False) for f in frames) + "\n").encode("utf-8")
    t0 = time.perf_counter()
    proc = subprocess.run(
        [cmd, *args],
        input=payload,
        env=env,
        capture_output=True,
        timeout=20,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    stdout_text = proc.stdout.decode("utf-8", errors="replace")
    stderr_text = proc.stderr.decode("utf-8", errors="replace")

    parsed_replies: Dict[Any, Any] = {}
    raw_lines = [ln for ln in stdout_text.splitlines() if ln.strip()]
    for ln in raw_lines:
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


# ---------------------------------------------------------------------------
# FastAPI App Factory
# ---------------------------------------------------------------------------


def create_app(
    *,
    repo_root: Optional[Path] = None,
    home_dir: Optional[Path] = None,
    session_token: Optional[str] = None,
    dev_mode: bool = False,
) -> FastAPI:
    root = (repo_root or REPO_ROOT_DEFAULT).resolve()
    token = session_token or secrets.token_urlsafe(32)
    staging = StagingManager(home_dir=home_dir)

    app = FastAPI(title="AiSkillSet Hub", version=read_repo_version(root), docs_url=None, redoc_url=None)
    app.state.session_token = token
    app.state.repo_root = root
    app.state.home_dir = home_dir

    # Strict Host & Origin Security Middleware (Blocks DNS Rebinding & Cross-Origin CSRF)
    @app.middleware("http")
    async def localhost_security_guard(request: Request, call_next):
        host = (request.headers.get("host") or "").split(":")[0].lower()
        if host not in {"127.0.0.1", "localhost", "testserver"}:
            return JSONResponse(
                status_code=403,
                content={"error": {"code": "FORBIDDEN_HOST", "message": f"Disallowed Host header: {host}"}},
            )

        origin = request.headers.get("origin")
        if origin:
            # SEC-07: Exact parsed Origin comparison (blocks http://localhost.attacker.invalid)
            parsed_origin = urllib.parse.urlparse(origin)
            orig_host = (parsed_origin.hostname or "").lower()
            valid_origin = (
                parsed_origin.scheme in {"http", "https"}
                and orig_host in {"127.0.0.1", "localhost"}
                and not parsed_origin.username
                and not parsed_origin.password
                and parsed_origin.path in ("", "/")
                and not parsed_origin.query
                and not parsed_origin.fragment
            )
            if not valid_origin:
                return JSONResponse(
                    status_code=403,
                    content={"error": {"code": "FORBIDDEN_ORIGIN", "message": "Cross-origin requests are blocked."}},
                )

        if request.method == "OPTIONS" and dev_mode and origin:
            return JSONResponse(
                status_code=200,
                content={},
                headers={
                    "Access-Control-Allow-Origin": origin,
                    "Access-Control-Allow-Headers": "Content-Type, X-Hub-Token",
                    "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
                },
            )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self' data:; connect-src 'self' http://127.0.0.1:* http://localhost:*; "
            "frame-ancestors 'none'; base-uri 'self'"
        )
        if dev_mode and origin:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Hub-Token"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        return response

    def require_token(x_hub_token: Optional[str] = Header(default=None)) -> None:
        if not x_hub_token or not hmac.compare_digest(x_hub_token, token):
            raise HTTPException(
                status_code=401,
                detail={"code": "UNAUTHORIZED", "message": "Missing or invalid X-Hub-Token."},
            )

    def get_store() -> BrainStore:
        return BrainStore(_resolve_brain_db(home_dir))

    # --- Health (Unauthenticated liveness only) ---
    @app.get("/api/health")
    def api_health() -> Dict[str, Any]:
        return {"status": "ok", "version": read_repo_version(root)}

    # --- Dashboard & System ---
    @app.get("/api/overview", dependencies=[Depends(require_token)])
    def api_overview() -> Dict[str, Any]:
        state = load_install_state(home_dir)
        brain_stats = get_store().stats()
        skills = discover_repo_skills(root)
        disabled = set(state.get("disabled_skills", [])) if state else set()
        workflows = discover_repo_workflows(root)
        tools_list = sorted(f.stem for f in (root / "tools").glob("*.py") if f.name != "__init__.py") if (root / "tools").exists() else []
        mcp_path = _resolve_mcp_config_path(home_dir)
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

    @app.post("/api/actions/doctor", dependencies=[Depends(require_token)])
    def api_doctor() -> Dict[str, Any]:
        return run_doctor(root, home_dir=home_dir)

    @app.post("/api/actions/sync", dependencies=[Depends(require_token)])
    def api_sync() -> Dict[str, Any]:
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

    # --- Updates & Rollback ---
    @app.get("/api/updates/check", dependencies=[Depends(require_token)])
    def api_updates_check() -> Dict[str, Any]:
        return {
            "release": check_github_release(root, home_dir=home_dir),
            "snapshots": list_rollback_snapshots(home_dir=home_dir),
        }

    @app.post("/api/updates/apply", dependencies=[Depends(require_token)])
    def api_updates_apply(dry_run: bool = False) -> Dict[str, Any]:
        try:
            return perform_self_update(root, home_dir=home_dir, dry_run=dry_run)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "UPDATE_FAILED", "message": str(exc)})

    @app.post("/api/updates/rollback", dependencies=[Depends(require_token)])
    def api_updates_rollback(req: RollbackRequest) -> Dict[str, Any]:
        try:
            return rollback_from_snapshot(root, req.snapshot_name, home_dir=home_dir)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "ROLLBACK_FAILED", "message": str(exc)})

    # --- Store & Pre-Install Security Gate ---
    @app.get("/api/store/catalog", dependencies=[Depends(require_token)])
    def api_store_catalog() -> Dict[str, Any]:
        return load_merged_catalog(root, home_dir=home_dir)

    @app.get("/api/store/package/{pkg_id}/preview", dependencies=[Depends(require_token)])
    def api_store_preview(pkg_id: str) -> Dict[str, Any]:
        cat = load_merged_catalog(root, home_dir=home_dir)
        pkg = next((p for p in cat["packages"] if p["id"] == pkg_id), None)
        if not pkg:
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Package '{pkg_id}' not found."})

        src = pkg.get("source") or {}
        if src.get("kind") == "builtin" and src.get("path"):
            local_target = root / src["path"]
            if local_target.exists():
                return {"package": pkg, "security": scan_package(local_target), "source": "local"}

        if src.get("kind") == "github":
            if pkg["type"] == "mcp_server":
                return {
                    "package": pkg,
                    "security": {
                        "risk_level": "REVIEW",
                        "badge": "REVIEW (Executable Code)",
                        "risk_score": 15,
                        "has_executable_code": True,
                        "files_scanned": 0,
                        "file_tree": [],
                        "counts": {"critical": 0, "high": 0, "medium": 1, "low": 0},
                        "findings": [
                            {
                                "file": "mcp_config.json",
                                "line": 1,
                                "rule": "MCP_EXTERNAL_COMMAND",
                                "severity": "medium",
                                "category": "code",
                                "message": f"Registers stdio command `{src.get('mcp_command')} {' '.join(src.get('mcp_args', []))}` in Antigravity.",
                                "snippet": str(src.get("mcp_command", "")),
                            }
                        ],
                        "preview_markdown": f"# {pkg['name']}\n\n{pkg['description']}\n\nCommand: `{src.get('mcp_command')} {' '.join(src.get('mcp_args', []))}`",
                    },
                    "source": "catalog_mcp",
                }
            # Fetch remote package into temp dir for live security scan
            target_url = src.get("raw_url") or f"https://github.com/{src.get('repo')}/tree/{src.get('branch', 'main')}/{src.get('subpath', '')}"
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    stage_dir = Path(tmp) / "pkg"
                    stage_package_from_url(target_url, stage_dir, repo_root=root, home_dir=home_dir)
                    return {"package": pkg, "security": scan_package(stage_dir), "source": "remote_live"}
            except Exception as exc:
                return {
                    "package": pkg,
                    "security": None,
                    "offline_warning": f"Could not fetch live preview from GitHub ({exc}).",
                }
        return {"package": pkg, "security": None}

    @app.post("/api/store/stage/url", dependencies=[Depends(require_token)])
    def api_stage_url(req: StageUrlRequest) -> Dict[str, Any]:
        try:
            inferred_id = req.package_id.strip() or Path(req.url.rstrip("/")).stem or "custom-skill"
            return staging.stage_from_url(
                req.url,
                repo_root=root,
                package_id=inferred_id,
                package_type=req.package_type,
                subpath=req.subpath,
                home_dir=home_dir,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "STAGE_FAILED", "message": str(exc)})

    @app.post("/api/store/stage/zip", dependencies=[Depends(require_token)])
    async def api_stage_zip(
        file: UploadFile = File(...),
        package_id: str = Form(default=""),
        package_type: str = Form(default="skill"),
    ) -> Dict[str, Any]:
        max_upload = 50 * 1024 * 1024
        try:
            chunks: List[bytes] = []
            total = 0
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_upload:
                    raise HTTPException(
                        status_code=413,
                        detail={"code": "PAYLOAD_TOO_LARGE", "message": "Uploaded ZIP exceeds 50 MB limit."},
                    )
                chunks.append(chunk)
            raw = b"".join(chunks)
            inferred_id = package_id.strip() or Path(file.filename or "uploaded-pkg.zip").stem
            return staging.stage_from_zip(raw, package_id=inferred_id, package_type=package_type)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "ZIP_STAGE_FAILED", "message": str(exc)})

    @app.post("/api/store/stage/{stage_id}/commit", dependencies=[Depends(require_token)])
    def api_commit_stage(stage_id: str, req: CommitStageRequest) -> Dict[str, Any]:
        try:
            return staging.commit_staged(
                stage_id,
                repo_root=root,
                home_dir=home_dir,
                override_id=req.override_id,
                override_type=req.override_type,
                allow_high_risk=req.allow_high_risk,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "COMMIT_FAILED", "message": str(exc)})

    @app.post("/api/store/install/catalog/{pkg_id}", dependencies=[Depends(require_token)])
    def api_install_catalog_pkg(pkg_id: str, req: CatalogInstallRequest) -> Dict[str, Any]:
        cat = load_merged_catalog(root, home_dir=home_dir)
        pkg = next((p for p in cat["packages"] if p["id"] == pkg_id), None)
        if not pkg:
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Package '{pkg_id}' not found."})

        src = pkg.get("source") or {}
        if pkg["type"] == "mcp_server" and src.get("kind") == "github":
            if not req.confirm:
                raise HTTPException(
                    status_code=409,
                    detail={"code": "SECURITY_CONFIRM_REQUIRED", "message": "Review security report and set confirm=true to install external MCP."},
                )
            return install_mcp_from_catalog(pkg, repo_root=root, home_dir=home_dir, custom_env=req.custom_env)

        if src.get("kind") == "builtin":
            if pkg["type"] == "skill":
                return toggle_skill_enabled(pkg_id, True, repo_root=root, home_dir=home_dir)
            api_sync()
            return {"ok": True, "package_id": pkg_id, "synced": True}

        if src.get("kind") == "github":
            url = f"https://github.com/{src['repo']}/tree/{src.get('branch', 'main')}/{src.get('subpath', '')}" if src.get("subpath") else (src.get("raw_url") or f"https://github.com/{src['repo']}")
            staged = staging.stage_from_url(url, repo_root=root, package_id=pkg_id, package_type=pkg["type"], home_dir=home_dir)
            if not req.confirm:
                return {"requires_confirm": True, "staged": staged}
            return staging.commit_staged(staged["stage_id"], repo_root=root, home_dir=home_dir)

        raise HTTPException(status_code=400, detail={"code": "UNSUPPORTED_SOURCE", "message": "Unsupported package source."})

    @app.post("/api/store/install/bundle/{bundle_id}", dependencies=[Depends(require_token)])
    def api_install_bundle(bundle_id: str) -> Dict[str, Any]:
        cat = load_merged_catalog(root, home_dir=home_dir)
        bundle = next((b for b in cat["bundles"] if b["id"] == bundle_id), None)
        if not bundle:
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Bundle '{bundle_id}' not found."})
        installed_ids: List[str] = []
        for pid in bundle.get("package_ids", []):
            pkg = next((p for p in cat["packages"] if p["id"] == pid), None)
            if pkg and pkg["type"] == "skill" and (root / "skills" / pid / "SKILL.md").exists():
                toggle_skill_enabled(pid, True, repo_root=root, home_dir=home_dir)
                installed_ids.append(pid)
            elif pkg and (pkg.get("source") or {}).get("kind") == "builtin":
                installed_ids.append(pid)
        api_sync()
        return {"ok": True, "bundle_id": bundle_id, "activated_packages": installed_ids}

    @app.delete("/api/store/uninstall/{pkg_type}/{pkg_id}", dependencies=[Depends(require_token)])
    def api_uninstall_pkg(pkg_type: str, pkg_id: str) -> Dict[str, Any]:
        try:
            return uninstall_package(pkg_id, pkg_type, repo_root=root, home_dir=home_dir)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "UNINSTALL_FAILED", "message": str(exc)})

    # --- Installed Skills & Workflows Manager ---
    @app.get("/api/skills", dependencies=[Depends(require_token)])
    def api_list_skills() -> List[Dict[str, Any]]:
        state = load_install_state(home_dir)
        disabled = set(state.get("disabled_skills", [])) if state else set()
        catalog = load_merged_catalog(root, home_dir=home_dir)
        official_ids = {p["id"] for p in catalog["packages"] if p["type"] == "skill" and p["trust_tier"] == "official"}
        token_rep = audit_skills(root)
        metrics_by_id = {m["id"]: m for m in token_rep.get("skills", [])}
        out: List[Dict[str, Any]] = []
        for sk in discover_repo_skills(root):
            sk_dir = root / "skills" / sk
            raw = (sk_dir / "SKILL.md").read_text(encoding="utf-8", errors="replace")
            meta = _parse_skill_frontmatter(raw)
            files = sorted(str(p.relative_to(sk_dir)).replace("\\", "/") for p in sk_dir.rglob("*") if p.is_file())
            m = metrics_by_id.get(sk, {})
            out.append(
                {
                    "id": sk,
                    "name": meta["name"] or sk,
                    "description": meta["description"],
                    "priority": meta["priority"],
                    "triggers": meta["triggers"],
                    "enabled": sk not in disabled,
                    "origin": "official" if sk in official_ids else "custom",
                    "files": files,
                    "lines": len(raw.splitlines()),
                    "approx_tokens": m.get("approx_tokens", max(1, len(raw) // 4)),
                    "health_status": m.get("status", "ok"),
                }
            )
        return out

    @app.get("/api/skills/{skill_id}", dependencies=[Depends(require_token)])
    def api_get_skill(skill_id: str) -> Dict[str, Any]:
        sk_file = (root / "skills" / skill_id / "SKILL.md").resolve()
        if not sk_file.is_relative_to((root / "skills").resolve()) or not sk_file.exists():
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Skill '{skill_id}' not found."})
        content = sk_file.read_text(encoding="utf-8")
        return {
            "id": skill_id,
            "content": content,
            "meta": _parse_skill_frontmatter(content),
            "security": scan_package(sk_file.parent),
        }

    @app.put("/api/skills/{skill_id}", dependencies=[Depends(require_token)])
    def api_save_skill(skill_id: str, req: SkillSaveRequest) -> Dict[str, Any]:
        sk_file = (root / "skills" / skill_id / "SKILL.md").resolve()
        if not sk_file.is_relative_to((root / "skills").resolve()) or not sk_file.exists():
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Skill '{skill_id}' not found."})
        sk_file.write_text(req.content, encoding="utf-8")
        state = load_install_state(home_dir)
        if state:
            install_or_reconfigure(
                root,
                mode=state.get("mode", "register"),
                use_venv=bool(state.get("use_venv", False)),
                brain_db_path=state.get("brain_db_path"),
                antigravity_paths=state.get("antigravity_paths"),
                home_dir=home_dir,
                previous_state=state,
                disabled_skills=state.get("disabled_skills", []),
            )
        return {"ok": True, "id": skill_id, "lines": len(req.content.splitlines())}

    @app.post("/api/skills/{skill_id}/toggle", dependencies=[Depends(require_token)])
    def api_toggle_skill(skill_id: str, req: SkillToggleRequest) -> Dict[str, Any]:
        try:
            return toggle_skill_enabled(skill_id, req.enabled, repo_root=root, home_dir=home_dir)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "TOGGLE_FAILED", "message": str(exc)})

    @app.post("/api/skills/create", dependencies=[Depends(require_token)])
    def api_create_skill(req: CreateSkillRequest) -> Dict[str, Any]:
        try:
            return create_new_skill(
                root,
                name=req.name,
                description=req.description,
                triggers=req.triggers,
                tools=req.tools,
                priority=req.priority,
                rules_markdown=req.rules_markdown,
                anti_patterns=req.anti_patterns,
                home_dir=home_dir,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "CREATE_FAILED", "message": str(exc)})

    @app.get("/api/workflows", dependencies=[Depends(require_token)])
    def api_list_workflows() -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for wf in discover_repo_workflows(root):
            p = root / "workflows" / f"{wf}.md"
            raw = p.read_text(encoding="utf-8", errors="replace")
            meta = _parse_skill_frontmatter(raw)
            out.append({"id": wf, "name": f"/{wf}", "description": meta["description"], "content": raw})
        return out

    # --- Tools & MCP Studio ---
    @app.get("/api/mcp/servers", dependencies=[Depends(require_token)])
    def api_list_mcp_servers() -> Dict[str, Any]:
        mcp_path = _resolve_mcp_config_path(home_dir)
        data = read_json_safe(mcp_path) if mcp_path.exists() else {}
        return {"mcp_config_path": str(mcp_path), "servers": data.get("mcpServers") or {}}

    @app.post("/api/mcp/servers", dependencies=[Depends(require_token)])
    def api_upsert_mcp_server(req: McpServerUpsertRequest) -> Dict[str, Any]:
        mcp_path = _resolve_mcp_config_path(home_dir)
        data = read_json_safe(mcp_path) if mcp_path.exists() else {}
        servers = data.setdefault("mcpServers", {})
        entry: Dict[str, Any] = {"command": req.command, "args": req.args}
        if req.env:
            entry["env"] = req.env
        servers[req.id] = entry
        write_json_clean(mcp_path, data, create_backup=True)
        return {"ok": True, "id": req.id, "servers": servers}

    @app.delete("/api/mcp/servers/{server_id}", dependencies=[Depends(require_token)])
    def api_delete_mcp_server(server_id: str) -> Dict[str, Any]:
        mcp_path = _resolve_mcp_config_path(home_dir)
        data = read_json_safe(mcp_path) if mcp_path.exists() else {}
        servers = data.get("mcpServers") or {}
        if server_id not in servers:
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Server '{server_id}' not found."})
        del servers[server_id]
        write_json_clean(mcp_path, data, create_backup=True)
        return {"ok": True, "deleted": server_id}

    @app.post("/api/mcp/playground", dependencies=[Depends(require_token)])
    def api_mcp_playground(req: McpPlaygroundRequest) -> Dict[str, Any]:
        mcp_path = _resolve_mcp_config_path(home_dir)
        servers = (read_json_safe(mcp_path).get("mcpServers") or {}) if mcp_path.exists() else {}
        srv = servers.get(req.server_id)
        if not srv:
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"MCP server '{req.server_id}' not configured."})
        try:
            return _run_mcp_playground(srv, req.action, req.tool_name, req.arguments)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "PLAYGROUND_ERROR", "message": str(exc)})

    @app.post("/api/tools/run/project-scanner", dependencies=[Depends(require_token)])
    def api_run_project_scanner(req: ToolRunPathRequest) -> Dict[str, Any]:
        try:
            return scan_project(req.target_path, max_depth=max(1, min(6, req.max_depth)))
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "SCAN_ERROR", "message": str(exc)})

    @app.post("/api/tools/run/frontend-auditor", dependencies=[Depends(require_token)])
    def api_run_frontend_auditor(req: ToolRunPathRequest) -> Dict[str, Any]:
        try:
            return audit_target(req.target_path)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "AUDIT_ERROR", "message": str(exc)})

    # --- Audit Center, Profiles, Stack Recommender, IDE Export & Git Hooks (v2.0.0) ---
    @app.get("/api/audit/auditors", dependencies=[Depends(require_token)])
    def api_list_auditors() -> Dict[str, Any]:
        return {"auditors": sorted(BUILTIN_AUDITORS.keys())}

    @app.post("/api/audit/run", dependencies=[Depends(require_token)])
    def api_audit_run(req: AuditRunRequest) -> Dict[str, Any]:
        try:
            rep = run_audit(
                req.target_path,
                mode=req.mode,
                only=req.only,
                run_external=False,
                record_db_path=_resolve_brain_db(home_dir) if req.record else None,
            )
            exported = emit_report(rep, req.export_format) if req.export_format != "json" else ""
            return {"report": rep, "exported_text": exported}
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "AUDIT_RUN_ERROR", "message": str(exc)})

    @app.get("/api/audit/history", dependencies=[Depends(require_token)])
    def api_audit_history(project: Optional[str] = None, limit: int = 30) -> List[Dict[str, Any]]:
        return get_store().get_audit_history(project_name=project or None, limit=limit)

    @app.get("/api/profiles", dependencies=[Depends(require_token)])
    def api_list_profiles() -> Dict[str, Any]:
        st = load_install_state(home_dir)
        return {
            "active_profile": st.get("active_profile", "all") if st else "all",
            "profiles": discover_profiles(root),
        }

    @app.post("/api/profiles/activate", dependencies=[Depends(require_token)])
    def api_activate_profile(req: ProfileActivateRequest) -> Dict[str, Any]:
        try:
            st = load_install_state(home_dir)
            if st is None:
                res = install_or_reconfigure(root, home_dir=home_dir, profile=req.profile)
                return {"ok": True, "active_profile": req.profile, "state": res["state"]}
            upd = update_installation(root, home_dir=home_dir, profile=req.profile)
            if not upd.get("ok"):
                raise ValueError(upd.get("error", "Profile activation failed"))
            return {"ok": True, "active_profile": req.profile, "update": upd}
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "PROFILE_ERROR", "message": str(exc)})

    @app.post("/api/recommend", dependencies=[Depends(require_token)])
    def api_recommend_stack(req: ToolRunPathRequest) -> Dict[str, Any]:
        try:
            return recommend_stack(req.target_path, repo_root=root, db_path=_resolve_brain_db(home_dir))
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "RECOMMEND_ERROR", "message": str(exc)})

    @app.post("/api/ide/export", dependencies=[Depends(require_token)])
    def api_ide_export(req: IdeExportRequest) -> Dict[str, Any]:
        try:
            return export_for_ide(req.target_path, ide=req.ide, profile=req.profile, repo_root=root)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "IDE_EXPORT_ERROR", "message": str(exc)})

    @app.post("/api/hooks/manage", dependencies=[Depends(require_token)])
    def api_hooks_manage(req: HookManageRequest) -> Dict[str, Any]:
        try:
            if req.action == "install":
                return install_pre_commit_hook(req.target_path, engram_root=root)
            return uninstall_pre_commit_hook(req.target_path)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "HOOK_ERROR", "message": str(exc)})

    # --- Brain Memory Explorer & Knowledge Graph ---
    @app.get("/api/brain/stats", dependencies=[Depends(require_token)])
    def api_brain_stats() -> Dict[str, Any]:
        return get_store().stats()

    @app.get("/api/brain/memories", dependencies=[Depends(require_token)])
    def api_brain_memories(
        q: str = "",
        project: Optional[str] = None,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        store = get_store()
        if q.strip():
            return store.search_memory(
                q,
                project_name=project or None,
                category=category or None,
                tags=[tag] if tag else None,
                limit=limit,
                include_content=True,
            )
        items = store.list_memories(
            project_name=project or None,
            category=category or None,
            tag=tag or None,
            limit=limit,
        )
        # Hydrate full content for quick preview
        hydrated = []
        for it in items:
            full = store.get_memory(it["id"], increment_usage=False)
            if full:
                hydrated.append(full)
        return hydrated

    @app.get("/api/brain/memories/{memory_id}", dependencies=[Depends(require_token)])
    def api_brain_get(memory_id: int) -> Dict[str, Any]:
        item = get_store().get_memory(memory_id, increment_usage=False)
        if not item:
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Memory #{memory_id} not found."})
        return item

    @app.post("/api/brain/memories", dependencies=[Depends(require_token)])
    def api_brain_create(req: MemoryCreateRequest) -> Dict[str, Any]:
        try:
            return get_store().save_memory(**req.model_dump())
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "INVALID_MEMORY", "message": str(exc)})

    @app.put("/api/brain/memories/{memory_id}", dependencies=[Depends(require_token)])
    def api_brain_update(memory_id: int, req: MemoryUpdateRequest) -> Dict[str, Any]:
        res = get_store().update_memory(memory_id, **req.model_dump())
        if not res:
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Memory #{memory_id} not found."})
        return res

    @app.delete("/api/brain/memories/{memory_id}", dependencies=[Depends(require_token)])
    def api_brain_delete(memory_id: int) -> Dict[str, Any]:
        ok = get_store().delete_memory(memory_id)
        return {"deleted": ok, "id": memory_id}

    @app.get("/api/brain/graph", dependencies=[Depends(require_token)])
    def api_brain_graph() -> Dict[str, Any]:
        payload = get_store().export_json()
        nodes = [
            {
                "id": m["id"],
                "title": m["title"],
                "project_name": m["project_name"],
                "category": m["category"],
                "tags": m["tags"],
                "usage_count": m["usage_count"],
            }
            for m in payload["memories"]
        ]
        return {"nodes": nodes, "edges": payload["links"]}

    @app.post("/api/brain/links", dependencies=[Depends(require_token)])
    def api_brain_link(req: MemoryLinkRequest) -> Dict[str, Any]:
        try:
            return get_store().link_memories(req.source_id, req.target_id, relation=req.relation, note=req.note)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "LINK_FAILED", "message": str(exc)})

    @app.get("/api/brain/export", dependencies=[Depends(require_token)])
    def api_brain_export() -> Dict[str, Any]:
        return get_store().export_json()

    @app.post("/api/brain/import", dependencies=[Depends(require_token)])
    def api_brain_import(payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            return get_store().import_json(payload)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "IMPORT_FAILED", "message": str(exc)})

    @app.get("/api/brain/backups", dependencies=[Depends(require_token)])
    def api_brain_backups() -> List[Dict[str, Any]]:
        bdir = get_brain_dir(home_dir) / "backups"
        if not bdir.exists():
            return []
        out = []
        for f in sorted(bdir.glob("*.db"), reverse=True):
            out.append({"name": f.name, "size_kb": round(f.stat().st_size / 1024, 1), "path": str(f)})
        return out

    # --- Local Telemetry & Blueprints (Zero-Cloud) ---
    @app.get("/api/telemetry", dependencies=[Depends(require_token)])
    def api_telemetry() -> Dict[str, Any]:
        return get_store().get_telemetry()

    @app.get("/api/blueprints", dependencies=[Depends(require_token)])
    def api_list_blueprints() -> Dict[str, Any]:
        from tools.blueprint_manager import list_blueprints

        return {"blueprints": list_blueprints(db_path=get_store().db_path)}

    @app.post("/api/blueprints/export", dependencies=[Depends(require_token)])
    def api_export_blueprint(payload: Dict[str, Any]) -> Dict[str, Any]:
        from tools.blueprint_manager import export_blueprint

        try:
            return export_blueprint(
                project_name=str(payload.get("project_name") or "").strip(),
                target_dir=str(payload.get("target_dir") or "."),
                files=payload.get("files") or None,
                title=payload.get("title") or None,
                db_path=get_store().db_path,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "BLUEPRINT_EXPORT_FAILED", "message": str(exc)})

    @app.post("/api/blueprints/apply", dependencies=[Depends(require_token)])
    def api_apply_blueprint(payload: Dict[str, Any]) -> Dict[str, Any]:
        from tools.blueprint_manager import apply_blueprint

        try:
            return apply_blueprint(
                memory_id=int(payload["memory_id"]),
                dest_dir=str(payload.get("dest_dir") or "."),
                db_path=get_store().db_path,
                dry_run=bool(payload.get("dry_run", False)),
                overwrite=bool(payload.get("overwrite", False)),
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "BLUEPRINT_APPLY_FAILED", "message": str(exc)})

    # --- Settings & Community PR Packager ---
    @app.get("/api/config", dependencies=[Depends(require_token)])
    def api_get_config() -> Dict[str, Any]:
        cfg = load_hub_config(root, home_dir=home_dir)
        masked = dict(cfg)
        masked["has_github_token"] = bool((cfg.get("github_token") or "").strip())
        masked["github_token"] = ""  # Never leak raw token back to browser
        return masked

    @app.put("/api/config", dependencies=[Depends(require_token)])
    def api_put_config(req: HubConfigUpdateRequest) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        if req.github_repo is not None:
            updates["github_repo"] = req.github_repo.strip()
        if req.branch is not None:
            updates["branch"] = req.branch.strip() or "main"
        if req.extra_registries is not None:
            updates["extra_registries"] = [u.strip() for u in req.extra_registries if u.strip()]
        if req.github_token is not None and req.github_token != "__UNCHANGED__":
            updates["github_token"] = req.github_token.strip()
        saved = save_hub_config(root, updates, home_dir=home_dir)
        masked = dict(saved)
        masked["has_github_token"] = bool((saved.get("github_token") or "").strip())
        masked["github_token"] = ""
        return masked

    @app.post("/api/packager/export", dependencies=[Depends(require_token)])
    def api_packager_export(req: PackagerExportRequest) -> Dict[str, Any]:
        try:
            meta, zip_bytes = build_store_pr_bundle(
                root,
                pkg_id=req.pkg_id,
                pkg_type=req.pkg_type,
                author=req.author,
                license_id=req.license_id,
                github_repo=req.github_repo,
                description=req.description,
                tags=req.tags,
            )
            return {
                **meta,
                "zip_filename": f"{req.pkg_id}.zip",
                "zip_base64": base64.b64encode(zip_bytes).decode("ascii"),
            }
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "PACKAGE_EXPORT_FAILED", "message": str(exc)})

    # --- Serve Compiled Frontend Static Bundle (Zero-Node Runtime) ---
    dist_dir = root / "hub" / "frontend" / "dist"
    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", response_class=HTMLResponse)
    def serve_spa(full_path: str) -> HTMLResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "API endpoint not found."})
        index_html = dist_dir / "index.html"
        if not index_html.exists():
            return HTMLResponse(
                content=(
                    "<html><body style='background:#08090b;color:#f4f5f7;font-family:sans-serif;padding:40px'>"
                    "<h1>AiSkillSet Hub</h1>"
                    "<p>Frontend build not found at <code>hub/frontend/dist/index.html</code>.</p>"
                    "<p>Run <code>cd hub/frontend && npm install && npm run build</code>.</p>"
                    "</body></html>"
                ),
                status_code=200,
            )
        html = index_html.read_text(encoding="utf-8")
        meta_tag = f'<meta name="hub-token" content="{token}" />'
        if "</head>" in html:
            html = html.replace("</head>", f"  {meta_tag}\n</head>", 1)
        else:
            html = meta_tag + html
        return HTMLResponse(content=html, status_code=200)

    return app

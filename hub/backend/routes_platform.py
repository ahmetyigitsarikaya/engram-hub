#!/usr/bin/env python3
"""
Platform Routes for engram-hub FastAPI Backend (`hub/backend/routes_platform.py`).

Registers Audit Center, Profiles, Stack Recommender, IDE Exporter, Git Hooks,
Local Telemetry, and Blueprint endpoints cleanly outside `app.py`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from installer_core import discover_profiles, install_or_reconfigure, load_install_state, update_installation
from memory.brain_store import BrainStore
from tools.audit_runner import BUILTIN_AUDITORS, run_audit
from tools.audit_schema import emit_report
from tools.blueprint_manager import apply_blueprint, export_blueprint, list_blueprints
from tools.git_hooks import install_pre_commit_hook, uninstall_pre_commit_hook
from tools.ide_exporter import export_for_ide
from tools.ide_sync import detect_ide_targets, sync_multiple_ides, unsync_ide
from tools.path_policy import validate_workspace_path
from tools.stack_recommender import recommend_stack


class AuditRunRequest(BaseModel):
    target_path: str
    mode: str = Field(default="quick", pattern="^(quick|full|only)$")
    only: Optional[List[str]] = None
    export_format: str = Field(default="json", pattern="^(json|markdown|sarif)$")
    record: bool = True


class ProfileActivateRequest(BaseModel):
    profile: str


class IdeExportRequest(BaseModel):
    target_path: str
    ide: str = Field(pattern="^(cursor|claude|codex|opencode|windsurf|vscode|agents)$")
    profile: Optional[str] = None


class IdeSyncRequest(BaseModel):
    targets: List[str] = Field(default_factory=lambda: ["all"])
    profile: str = Field(default="all", max_length=64)


class IdeUnsyncRequest(BaseModel):
    target: str = Field(pattern="^(claude|cursor|codex|opencode|windsurf)$")


class HookManageRequest(BaseModel):
    target_path: str
    action: str = Field(pattern="^(install|uninstall)$")


class RecommendPathRequest(BaseModel):
    target_path: str
    max_depth: int = 4


def register_platform_routes(
    app: FastAPI,
    *,
    root: Path,
    home_dir: Optional[Path],
    require_token: Callable[..., Any],
    get_store: Callable[[], BrainStore],
    resolve_brain_db: Callable[[Optional[Path]], Path],
) -> None:
    @app.get("/api/audit/auditors", dependencies=[Depends(require_token)])
    def api_list_auditors() -> Dict[str, Any]:
        return {"auditors": sorted(BUILTIN_AUDITORS.keys())}

    @app.post("/api/audit/run", dependencies=[Depends(require_token)])
    def api_audit_run(req: AuditRunRequest) -> Dict[str, Any]:
        try:
            safe_path = validate_workspace_path(req.target_path, must_exist=True)
            rep = run_audit(
                safe_path,
                mode=req.mode,
                only=req.only,
                run_external=False,
                record_db_path=resolve_brain_db(home_dir) if req.record else None,
            )
            exported = emit_report(rep, req.export_format) if req.export_format != "json" else ""
            return {"report": rep, "exported_text": exported}
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "AUDIT_RUN_ERROR", "message": str(exc)})

    @app.get("/api/audit/history", dependencies=[Depends(require_token)])
    def api_audit_history(project: Optional[str] = None, limit: int = Query(default=30, ge=1, le=100)) -> List[Dict[str, Any]]:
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
    def api_recommend_stack(req: RecommendPathRequest) -> Dict[str, Any]:
        try:
            safe_path = validate_workspace_path(req.target_path, must_exist=True)
            return recommend_stack(safe_path, repo_root=root, db_path=resolve_brain_db(home_dir))
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "RECOMMEND_ERROR", "message": str(exc)})

    @app.get("/api/ide/targets", dependencies=[Depends(require_token)])
    def api_ide_targets() -> Dict[str, Any]:
        return {"targets": detect_ide_targets(repo_root=root, home_dir=home_dir)}

    @app.post("/api/ide/sync", dependencies=[Depends(require_token)])
    def api_ide_sync(req: IdeSyncRequest) -> Dict[str, Any]:
        try:
            return sync_multiple_ides(req.targets, repo_root=root, home_dir=home_dir, profile=req.profile)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "IDE_SYNC_ERROR", "message": str(exc)})

    @app.post("/api/ide/unsync", dependencies=[Depends(require_token)])
    def api_ide_unsync(req: IdeUnsyncRequest) -> Dict[str, Any]:
        try:
            return unsync_ide(req.target, home_dir=home_dir)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "IDE_UNSYNC_ERROR", "message": str(exc)})

    @app.post("/api/ide/export", dependencies=[Depends(require_token)])
    def api_ide_export(req: IdeExportRequest) -> Dict[str, Any]:
        try:
            safe_path = validate_workspace_path(req.target_path, must_exist=False)
            return export_for_ide(safe_path, ide=req.ide, profile=req.profile or "all", repo_root=root)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "IDE_EXPORT_ERROR", "message": str(exc)})

    @app.post("/api/hooks/manage", dependencies=[Depends(require_token)])
    def api_hooks_manage(req: HookManageRequest) -> Dict[str, Any]:
        try:
            safe_path = validate_workspace_path(req.target_path, must_exist=True)
            if req.action == "install":
                return install_pre_commit_hook(safe_path, engram_root=root)
            return uninstall_pre_commit_hook(safe_path)
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "HOOK_ERROR", "message": str(exc)})

    @app.get("/api/telemetry", dependencies=[Depends(require_token)])
    def api_telemetry() -> Dict[str, Any]:
        return get_store().get_telemetry()

    @app.get("/api/blueprints", dependencies=[Depends(require_token)])
    def api_list_blueprints() -> Dict[str, Any]:
        return {"blueprints": list_blueprints(db_path=get_store().db_path)}

    @app.post("/api/blueprints/export", dependencies=[Depends(require_token)])
    def api_export_blueprint(payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            safe_path = validate_workspace_path(str(payload.get("target_dir") or "."), must_exist=True)
            return export_blueprint(
                project_name=str(payload.get("project_name") or "").strip(),
                target_dir=safe_path,
                files=payload.get("files") or None,
                title=payload.get("title") or None,
                db_path=get_store().db_path,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "BLUEPRINT_EXPORT_FAILED", "message": str(exc)})

    @app.post("/api/blueprints/apply", dependencies=[Depends(require_token)])
    def api_apply_blueprint(payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            safe_dest = validate_workspace_path(str(payload.get("dest_dir") or "."), must_exist=False)
            return apply_blueprint(
                memory_id=int(payload["memory_id"]),
                dest_dir=safe_dest,
                db_path=get_store().db_path,
                dry_run=bool(payload.get("dry_run", False)),
                overwrite=bool(payload.get("overwrite", False)),
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "BLUEPRINT_APPLY_FAILED", "message": str(exc)})

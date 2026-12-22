#!/usr/bin/env python3
"""
Store, Skills, Workflows & Community Packager Routes (`hub/backend/routes_store.py`).
"""

from __future__ import annotations

import base64
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from hub.backend.download_manager import DownloadInProgressError
from hub.backend.github_engine import stage_package_from_url
from hub.backend.hub_deps import require_hub_token
from hub.backend.registry_service import (
    build_store_pr_bundle,
    create_new_skill,
    install_mcp_from_catalog,
    load_merged_catalog,
    package_download_url,
    toggle_skill_enabled,
    uninstall_package,
)
from hub.backend.security_scanner import scan_package
from installer_core import (
    discover_repo_skills,
    discover_repo_workflows,
    install_or_reconfigure,
    load_install_state,
)
from tools.skill_token_auditor import audit_skills

router = APIRouter(dependencies=[Depends(require_hub_token)])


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


class PackagerExportRequest(BaseModel):
    pkg_id: str
    pkg_type: str = Field(pattern="^(skill|tool)$")
    author: str = "Community"
    license_id: str = "MIT"
    github_repo: str = "ahmetyigitsarikaya/engram-hub"
    description: str = ""
    tags: List[str] = Field(default_factory=list)


def _parse_skill_frontmatter(text: str) -> Dict[str, Any]:
    meta: Dict[str, Any] = {"name": "", "description": "", "priority": "medium", "triggers": []}
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return meta
    block = m.group(1)
    for key in ("name", "priority"):
        km = re.search(rf"^{key}\s*:\s*(.+)$", block, re.MULTILINE)
        if km:
            meta[key] = km.group(1).strip().strip("\"'")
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


def _sync_antigravity_state(root: Path, home_dir: Optional[Path]) -> None:
    prev = load_install_state(home_dir)
    install_or_reconfigure(
        root,
        mode=prev.get("mode", "register") if prev else "register",
        use_venv=bool(prev.get("use_venv", False)) if prev else False,
        brain_db_path=prev.get("brain_db_path") if prev else None,
        antigravity_paths=prev.get("antigravity_paths") if prev else None,
        home_dir=home_dir,
        previous_state=prev,
        disabled_skills=prev.get("disabled_skills", []) if prev else [],
    )


@router.get("/api/store/catalog")
def api_store_catalog(request: Request) -> Dict[str, Any]:
    return load_merged_catalog(request.app.state.repo_root, home_dir=request.app.state.home_dir)


@router.get("/api/store/package/{pkg_id}/preview")
def api_store_preview(pkg_id: str, request: Request) -> Dict[str, Any]:
    root, home_dir = request.app.state.repo_root, request.app.state.home_dir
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
            cmd_line = f"{src.get('mcp_command')} {' '.join(src.get('mcp_args', []))}".strip()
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
                    "findings": [{
                        "file": "mcp_config.json",
                        "line": 1,
                        "rule": "MCP_EXTERNAL_COMMAND",
                        "severity": "medium",
                        "category": "code",
                        "message": f"Registers stdio command `{cmd_line}` in Antigravity.",
                        "snippet": str(src.get("mcp_command", "")),
                    }],
                    "preview_markdown": f"# {pkg['name']}\n\n{pkg['description']}\n\nCommand: `{cmd_line}`",
                },
                "source": "catalog_mcp",
            }
        try:
            target_url = package_download_url(pkg)
            with tempfile.TemporaryDirectory() as tmp:
                stage_dir = Path(tmp) / "pkg"
                stage_package_from_url(target_url, stage_dir, repo_root=root, home_dir=home_dir)
                return {"package": pkg, "security": scan_package(stage_dir), "source": "remote_live"}
        except Exception as exc:
            return {"package": pkg, "security": None, "offline_warning": f"Could not fetch live preview from GitHub ({exc})."}
    return {"package": pkg, "security": None}


@router.post("/api/store/stage/url")
def api_stage_url(req: StageUrlRequest, request: Request) -> Dict[str, Any]:
    try:
        inferred_id = req.package_id.strip() or Path(req.url.rstrip("/")).stem or "custom-skill"
        return request.app.state.staging.stage_from_url(
            req.url,
            repo_root=request.app.state.repo_root,
            package_id=inferred_id,
            package_type=req.package_type,
            subpath=req.subpath,
            home_dir=request.app.state.home_dir,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "STAGE_FAILED", "message": str(exc)})


@router.post("/api/store/stage/zip")
async def api_stage_zip(
    request: Request,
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
        inferred_id = package_id.strip() or Path(file.filename or "uploaded-pkg.zip").stem
        return request.app.state.staging.stage_from_zip(b"".join(chunks), package_id=inferred_id, package_type=package_type)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "ZIP_STAGE_FAILED", "message": str(exc)})


@router.post("/api/store/stage/{stage_id}/commit")
def api_commit_stage(stage_id: str, req: CommitStageRequest, request: Request) -> Dict[str, Any]:
    try:
        return request.app.state.staging.commit_staged(
            stage_id,
            repo_root=request.app.state.repo_root,
            home_dir=request.app.state.home_dir,
            override_id=req.override_id,
            override_type=req.override_type,
            allow_high_risk=req.allow_high_risk,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "COMMIT_FAILED", "message": str(exc)})


@router.post("/api/store/install/catalog/{pkg_id}")
def api_install_catalog_pkg(pkg_id: str, req: CatalogInstallRequest, request: Request) -> Dict[str, Any]:
    root, home_dir = request.app.state.repo_root, request.app.state.home_dir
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
        _sync_antigravity_state(root, home_dir)
        return {"ok": True, "package_id": pkg_id, "synced": True}

    if src.get("kind") == "github":
        try:
            url = package_download_url(pkg)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail={"code": "UNSUPPORTED_SOURCE", "message": str(exc)})
        staged = request.app.state.staging.stage_from_url(
            url, repo_root=root, package_id=pkg_id, package_type=pkg["type"], home_dir=home_dir
        )
        if not req.confirm:
            return {"requires_confirm": True, "staged": staged}
        return request.app.state.staging.commit_staged(
            staged["stage_id"], repo_root=root, home_dir=home_dir, allow_high_risk=req.allow_high_risk
        )

    raise HTTPException(status_code=400, detail={"code": "UNSUPPORTED_SOURCE", "message": "Unsupported package source."})


@router.post("/api/store/install/bundle/{bundle_id}")
def api_install_bundle(bundle_id: str, request: Request) -> Dict[str, Any]:
    root, home_dir = request.app.state.repo_root, request.app.state.home_dir
    cat = load_merged_catalog(root, home_dir=home_dir)
    bundle = next((b for b in cat["bundles"] if b["id"] == bundle_id), None)
    if not bundle:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Bundle '{bundle_id}' not found."})

    by_id = {p["id"]: p for p in cat["packages"]}
    bundle_pkgs = [by_id[pid] for pid in bundle.get("package_ids", []) if pid in by_id]
    if any((p.get("source") or {}).get("kind") == "github" for p in bundle_pkgs):
        try:
            started = request.app.state.downloads.start_bundle_job(
                bundle, bundle_pkgs, repo_root=root, home_dir=home_dir
            )
        except DownloadInProgressError as exc:
            raise HTTPException(
                status_code=409,
                detail={"code": "DOWNLOAD_IN_PROGRESS", "message": str(exc), "job": exc.job},
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={"code": "BUNDLE_INSTALL_FAILED", "message": str(exc)},
            )
        return {"ok": True, "bundle_id": bundle_id, "mode": "background", **started}

    installed_ids: List[str] = []
    for pkg in bundle_pkgs:
        pid = pkg["id"]
        if pkg["type"] == "skill" and (root / "skills" / pid / "SKILL.md").exists():
            toggle_skill_enabled(pid, True, repo_root=root, home_dir=home_dir)
            installed_ids.append(pid)
        elif (pkg.get("source") or {}).get("kind") == "builtin":
            installed_ids.append(pid)
    _sync_antigravity_state(root, home_dir)
    return {"ok": True, "bundle_id": bundle_id, "mode": "sync", "activated_packages": installed_ids}


@router.get("/api/store/downloads/status")
def api_download_status(request: Request) -> Dict[str, Any]:
    return request.app.state.downloads.get_status()


@router.delete("/api/store/uninstall/{pkg_type}/{pkg_id}")
def api_uninstall_pkg(pkg_type: str, pkg_id: str, request: Request) -> Dict[str, Any]:
    try:
        return uninstall_package(pkg_id, pkg_type, repo_root=request.app.state.repo_root, home_dir=request.app.state.home_dir)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "UNINSTALL_FAILED", "message": str(exc)})


@router.get("/api/skills")
def api_list_skills(request: Request) -> List[Dict[str, Any]]:
    root, home_dir = request.app.state.repo_root, request.app.state.home_dir
    state = load_install_state(home_dir)
    disabled = set(state.get("disabled_skills", [])) if state else set()
    catalog = load_merged_catalog(root, home_dir=home_dir)
    official_ids = {p["id"] for p in catalog["packages"] if p["type"] == "skill" and p["trust_tier"] == "official"}
    metrics_by_id = {m["id"]: m for m in audit_skills(root).get("skills", [])}
    out: List[Dict[str, Any]] = []
    for sk in discover_repo_skills(root):
        sk_dir = root / "skills" / sk
        raw = (sk_dir / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        meta = _parse_skill_frontmatter(raw)
        files = sorted(str(p.relative_to(sk_dir)).replace("\\", "/") for p in sk_dir.rglob("*") if p.is_file())
        m = metrics_by_id.get(sk, {})
        out.append({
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
        })
    return out


@router.get("/api/skills/{skill_id}")
def api_get_skill(skill_id: str, request: Request) -> Dict[str, Any]:
    root = request.app.state.repo_root
    sk_file = (root / "skills" / skill_id / "SKILL.md").resolve()
    if not sk_file.is_relative_to((root / "skills").resolve()) or not sk_file.exists():
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Skill '{skill_id}' not found."})
    content = sk_file.read_text(encoding="utf-8")
    return {"id": skill_id, "content": content, "meta": _parse_skill_frontmatter(content), "security": scan_package(sk_file.parent)}


@router.put("/api/skills/{skill_id}")
def api_save_skill(skill_id: str, req: SkillSaveRequest, request: Request) -> Dict[str, Any]:
    root, home_dir = request.app.state.repo_root, request.app.state.home_dir
    sk_file = (root / "skills" / skill_id / "SKILL.md").resolve()
    if not sk_file.is_relative_to((root / "skills").resolve()) or not sk_file.exists():
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Skill '{skill_id}' not found."})
    sk_file.write_text(req.content, encoding="utf-8")
    if load_install_state(home_dir):
        _sync_antigravity_state(root, home_dir)
    return {"ok": True, "id": skill_id, "lines": len(req.content.splitlines())}


@router.post("/api/skills/{skill_id}/toggle")
def api_toggle_skill(skill_id: str, req: SkillToggleRequest, request: Request) -> Dict[str, Any]:
    try:
        return toggle_skill_enabled(skill_id, req.enabled, repo_root=request.app.state.repo_root, home_dir=request.app.state.home_dir)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "TOGGLE_FAILED", "message": str(exc)})


@router.post("/api/skills/create")
def api_create_skill(req: CreateSkillRequest, request: Request) -> Dict[str, Any]:
    try:
        return create_new_skill(
            request.app.state.repo_root,
            name=req.name,
            description=req.description,
            triggers=req.triggers,
            tools=req.tools,
            priority=req.priority,
            rules_markdown=req.rules_markdown,
            anti_patterns=req.anti_patterns,
            home_dir=request.app.state.home_dir,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "CREATE_FAILED", "message": str(exc)})


@router.get("/api/workflows")
def api_list_workflows(request: Request) -> List[Dict[str, Any]]:
    root = request.app.state.repo_root
    out: List[Dict[str, Any]] = []
    for wf in discover_repo_workflows(root):
        raw = (root / "workflows" / f"{wf}.md").read_text(encoding="utf-8", errors="replace")
        meta = _parse_skill_frontmatter(raw)
        out.append({"id": wf, "name": f"/{wf}", "description": meta["description"], "content": raw})
    return out


@router.post("/api/packager/export")
def api_packager_export(req: PackagerExportRequest, request: Request) -> Dict[str, Any]:
    try:
        meta, zip_bytes = build_store_pr_bundle(
            request.app.state.repo_root,
            pkg_id=req.pkg_id,
            pkg_type=req.pkg_type,
            author=req.author,
            license_id=req.license_id,
            github_repo=req.github_repo,
            description=req.description,
            tags=req.tags,
        )
        return {**meta, "zip_filename": f"{req.pkg_id}.zip", "zip_base64": base64.b64encode(zip_bytes).decode("ascii")}
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "PACKAGE_EXPORT_FAILED", "message": str(exc)})

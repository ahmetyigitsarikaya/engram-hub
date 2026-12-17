#!/usr/bin/env python3
"""
Brain Memory Explorer & Knowledge Graph Routes (`hub/backend/routes_brain.py`).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from hub.backend.hub_deps import get_brain_store, require_hub_token
from installer_core import get_brain_dir

router = APIRouter(dependencies=[Depends(require_hub_token)])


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


@router.get("/api/brain/stats")
def api_brain_stats(request: Request) -> Dict[str, Any]:
    return get_brain_store(request).stats()


@router.get("/api/brain/memories")
def api_brain_memories(
    request: Request,
    q: str = "",
    project: Optional[str] = None,
    category: Optional[str] = None,
    tag: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> List[Dict[str, Any]]:
    store = get_brain_store(request)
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
        offset=offset,
    )
    hydrated = []
    for it in items:
        full = store.get_memory(it["id"], increment_usage=False)
        if full:
            hydrated.append(full)
    return hydrated


@router.get("/api/brain/memories/{memory_id}")
def api_brain_get(memory_id: int, request: Request) -> Dict[str, Any]:
    item = get_brain_store(request).get_memory(memory_id, increment_usage=False)
    if not item:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Memory #{memory_id} not found."})
    return item


@router.post("/api/brain/memories")
def api_brain_create(req: MemoryCreateRequest, request: Request) -> Dict[str, Any]:
    try:
        return get_brain_store(request).save_memory(**req.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_MEMORY", "message": str(exc)})


@router.put("/api/brain/memories/{memory_id}")
def api_brain_update(memory_id: int, req: MemoryUpdateRequest, request: Request) -> Dict[str, Any]:
    res = get_brain_store(request).update_memory(memory_id, **req.model_dump())
    if not res:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": f"Memory #{memory_id} not found."})
    return res


@router.delete("/api/brain/memories/{memory_id}")
def api_brain_delete(memory_id: int, request: Request) -> Dict[str, Any]:
    ok = get_brain_store(request).delete_memory(memory_id)
    return {"deleted": ok, "id": memory_id}


@router.get("/api/brain/graph")
def api_brain_graph(request: Request) -> Dict[str, Any]:
    payload = get_brain_store(request).export_json()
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


@router.post("/api/brain/links")
def api_brain_link(req: MemoryLinkRequest, request: Request) -> Dict[str, Any]:
    try:
        return get_brain_store(request).link_memories(req.source_id, req.target_id, relation=req.relation, note=req.note)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "LINK_FAILED", "message": str(exc)})


@router.get("/api/brain/export")
def api_brain_export(request: Request) -> Dict[str, Any]:
    return get_brain_store(request).export_json()


@router.post("/api/brain/import")
def api_brain_import(payload: Dict[str, Any], request: Request) -> Dict[str, Any]:
    try:
        return get_brain_store(request).import_json(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "IMPORT_FAILED", "message": str(exc)})


@router.get("/api/brain/backups")
def api_brain_backups(request: Request) -> List[Dict[str, Any]]:
    home_dir = getattr(request.app.state, "home_dir", None)
    bdir = get_brain_dir(home_dir) / "backups"
    if not bdir.exists():
        return []
    return [
        {"name": f.name, "size_kb": round(f.stat().st_size / 1024, 1), "path": str(f)}
        for f in sorted(bdir.glob("*.db"), reverse=True)
    ]

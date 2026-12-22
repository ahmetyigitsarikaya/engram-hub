#!/usr/bin/env python3
"""
engram-hub Local FastAPI Backend (`hub/backend/app.py`).

Security Hardening:
- Binds strictly on 127.0.0.1 via launcher (`hub.py`).
- Enforces Host header allowlist (blocks DNS rebinding).
- Enforces exact parsed Origin header allowlist (blocks cross-origin CSRF).
- Enforces per-session cryptographic X-Hub-Token via `require_hub_token`.
- Injects session token into served index.html via <meta name="hub-token">.
"""

from __future__ import annotations

import secrets
import sys
import urllib.parse
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

REPO_ROOT_DEFAULT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from hub.backend.download_manager import DownloadManager
from hub.backend.hub_deps import require_hub_token, resolve_brain_db
from hub.backend.registry_service import StagingManager
from hub.backend.routes_brain import router as brain_router
from hub.backend.routes_cloud import router as cloud_router
from hub.backend.routes_platform import register_platform_routes
from hub.backend.routes_store import router as store_router
from hub.backend.routes_system import _mask_mcp_servers, router as system_router
from installer_core import read_repo_version
from memory.brain_store import BrainStore

__all__ = ["create_app", "_mask_mcp_servers"]

_CSP_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self' data:; connect-src 'self' http://127.0.0.1:* http://localhost:*; "
    "frame-ancestors 'none'; base-uri 'self'"
)


def _is_valid_local_origin(origin: str) -> bool:
    parsed = urllib.parse.urlparse(origin)
    orig_host = (parsed.hostname or "").lower()
    return (
        parsed.scheme in {"http", "https"}
        and orig_host in {"127.0.0.1", "localhost"}
        and not parsed.username
        and not parsed.password
        and parsed.path in ("", "/")
        and not parsed.query
        and not parsed.fragment
    )


def _apply_security_headers(response: JSONResponse | HTMLResponse | Any, *, dev_mode: bool, origin: Optional[str]) -> None:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = _CSP_POLICY
    if dev_mode and origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Hub-Token"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"


def _attach_security_middleware(app: FastAPI, *, dev_mode: bool) -> None:
    @app.middleware("http")
    async def localhost_security_guard(request: Request, call_next):
        host = (request.headers.get("host") or "").split(":")[0].lower()
        if host not in {"127.0.0.1", "localhost", "testserver"}:
            return JSONResponse(
                status_code=403,
                content={"error": {"code": "FORBIDDEN_HOST", "message": f"Disallowed Host header: {host}"}},
            )
        origin = request.headers.get("origin")
        if origin and not _is_valid_local_origin(origin):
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
        _apply_security_headers(response, dev_mode=dev_mode, origin=origin)
        return response


def _attach_spa_routes(app: FastAPI, *, root: Path, token: str) -> None:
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
                    "<h1>engram-hub</h1>"
                    "<p>Frontend build not found at <code>hub/frontend/dist/index.html</code>.</p>"
                    "<p>Run <code>cd hub/frontend && npm install && npm run build</code>.</p>"
                    "</body></html>"
                ),
                status_code=200,
            )
        html = index_html.read_text(encoding="utf-8")
        meta_tag = f'<meta name="hub-token" content="{token}" />'
        html = html.replace("</head>", f"  {meta_tag}\n</head>", 1) if "</head>" in html else (meta_tag + html)
        return HTMLResponse(content=html, status_code=200)


def create_app(
    *,
    repo_root: Optional[Path] = None,
    home_dir: Optional[Path] = None,
    session_token: Optional[str] = None,
    dev_mode: bool = False,
) -> FastAPI:
    root = (repo_root or REPO_ROOT_DEFAULT).resolve()
    token = session_token or secrets.token_urlsafe(32)

    app = FastAPI(title="engram-hub", version=read_repo_version(root), docs_url=None, redoc_url=None)
    app.state.session_token = token
    app.state.repo_root = root
    app.state.home_dir = home_dir
    app.state.staging = StagingManager(home_dir=home_dir)
    app.state.downloads = DownloadManager(staging=app.state.staging)

    _attach_security_middleware(app, dev_mode=dev_mode)

    @app.get("/api/health")
    def api_health() -> Dict[str, Any]:
        return {"status": "ok", "version": read_repo_version(root)}

    app.include_router(system_router)
    app.include_router(store_router)
    app.include_router(brain_router)
    app.include_router(cloud_router)

    def _get_store_for_platform() -> BrainStore:
        return BrainStore(resolve_brain_db(home_dir))

    register_platform_routes(
        app,
        root=root,
        home_dir=home_dir,
        require_token=require_hub_token,
        get_store=_get_store_for_platform,
        resolve_brain_db=resolve_brain_db,
    )
    _attach_spa_routes(app, root=root, token=token)
    return app

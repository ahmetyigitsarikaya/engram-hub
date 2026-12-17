#!/usr/bin/env python3
"""
Shared FastAPI Dependency & Path Helpers (`hub/backend/hub_deps.py`).
"""

from __future__ import annotations

import hmac
from pathlib import Path
from typing import Optional

from fastapi import Header, HTTPException, Request

from installer_core import AntigravityAdapter, get_brain_dir, load_install_state
from memory.brain_store import BrainStore


def resolve_brain_db(home_dir: Optional[Path]) -> Path:
    state = load_install_state(home_dir)
    if state and state.get("brain_db_path"):
        return Path(state["brain_db_path"]).expanduser().resolve()
    return (get_brain_dir(home_dir) / "brain.db").resolve()


def resolve_mcp_config_path(home_dir: Optional[Path]) -> Path:
    state = load_install_state(home_dir)
    if state and state.get("antigravity_paths", {}).get("mcp_config"):
        return Path(state["antigravity_paths"]["mcp_config"]).expanduser().resolve()
    return Path(AntigravityAdapter.detect_paths(home_dir)["mcp_config"]).resolve()


def require_hub_token(request: Request, x_hub_token: Optional[str] = Header(default=None)) -> None:
    expected = getattr(request.app.state, "session_token", "")
    if not x_hub_token or not expected or not hmac.compare_digest(x_hub_token, expected):
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHORIZED", "message": "Missing or invalid X-Hub-Token."},
        )


def get_brain_store(request: Request) -> BrainStore:
    home_dir = getattr(request.app.state, "home_dir", None)
    return BrainStore(resolve_brain_db(home_dir))

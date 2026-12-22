#!/usr/bin/env python3
"""
Local Hub Cloud Account, Local-Only Mode, Device Pairing & Sync Routes (`hub/backend/routes_cloud.py`).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from hub.backend.hub_deps import get_brain_store, require_hub_token
from memory.brain_store import BrainStore
from memory.cloud_auth import (
    get_hub_cloud_status,
    hub_login_or_register,
    hub_poll_device_pair,
    hub_start_device_pair,
    switch_to_local_only_mode,
)
from memory.cloud_sync import (
    DEFAULT_CLOUD_URL,
    is_cloud_sync_enabled,
    resolve_cloud_url,
    restore_roaming_setup,
    run_cloud_sync,
)

router = APIRouter(prefix="/api/cloud", dependencies=[Depends(require_hub_token)])


def _is_active_for_request(request: Request) -> bool:
    return is_cloud_sync_enabled() or getattr(request.app.state, "cloud_transport", None) is not None


def _require_cloud_enabled(request: Request) -> None:
    if not _is_active_for_request(request):
        raise HTTPException(
            status_code=503,
            detail={
                "code": "CLOUD_DISABLED_LOCAL_ONLY",
                "message": (
                    "Cloud sync is disabled; engram-hub runs in 100% local-first mode. "
                    "Self-hosted server support is reserved for a future release."
                ),
            },
        )


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LocalModeRequest(_StrictModel):
    disconnect: bool = False


class HubCloudLoginRequest(_StrictModel):
    cloud_url: str = Field(default=DEFAULT_CLOUD_URL, max_length=240)
    email: str = Field(..., min_length=5, max_length=180)
    password: str = Field(..., min_length=8, max_length=128)
    register_account: bool = False
    display_name: str = Field(default="", max_length=80)
    device_name: str = Field(default="", max_length=80)


class HubDeviceStartRequest(_StrictModel):
    cloud_url: str = Field(default=DEFAULT_CLOUD_URL, max_length=240)
    device_name: str = Field(default="", max_length=80)


class HubDevicePollRequest(_StrictModel):
    cloud_url: str = Field(default=DEFAULT_CLOUD_URL, max_length=240)
    code: str = Field(..., min_length=8, max_length=12)


class HubCloudSyncRequest(_StrictModel):
    space_id: Optional[str] = Field(default=None, max_length=64)


def _get_transport(request: Request):
    custom = getattr(request.app.state, "cloud_transport", None)
    return custom


@router.get("/status")
def api_cloud_status(
    request: Request,
    refresh: bool = Query(default=False),
    store: BrainStore = Depends(get_brain_store),
) -> Dict[str, Any]:
    if not _is_active_for_request(request):
        return {
            "disabled": True,
            "connected": False,
            "mode_choice": "local_only",
            "cloud_url": "",
            "account_email": "",
            "local_counts": {},
            "remote": {"reachable": False},
        }
    home_dir = getattr(request.app.state, "home_dir", None)
    transport = _get_transport(request)
    kwargs: Dict[str, Any] = {"store": store, "home_dir": home_dir, "fetch_remote": refresh}
    if transport is not None:
        kwargs["transport"] = transport
    return get_hub_cloud_status(**kwargs)


@router.post("/mode/local")
def api_cloud_mode_local(
    body: LocalModeRequest,
    request: Request,
    store: BrainStore = Depends(get_brain_store),
) -> Dict[str, Any]:
    home_dir = getattr(request.app.state, "home_dir", None)
    switch_to_local_only_mode(disconnect_existing=body.disconnect, home_dir=home_dir)
    return get_hub_cloud_status(store=store, home_dir=home_dir, fetch_remote=False)


@router.post("/auth/login")
def api_cloud_login(
    body: HubCloudLoginRequest,
    request: Request,
    store: BrainStore = Depends(get_brain_store),
) -> Dict[str, Any]:
    _require_cloud_enabled(request)
    home_dir = getattr(request.app.state, "home_dir", None)
    transport = _get_transport(request)
    kwargs: Dict[str, Any] = {
        "cloud_url": resolve_cloud_url(),
        "email": body.email,
        "password": body.password,
        "register": body.register_account,
        "display_name": body.display_name,
        "device_name": body.device_name,
        "home_dir": home_dir,
    }
    if transport is not None:
        kwargs["transport"] = transport
    try:
        hub_login_or_register(**kwargs)
        status_kwargs: Dict[str, Any] = {"store": store, "home_dir": home_dir, "fetch_remote": True}
        if transport is not None:
            status_kwargs["transport"] = transport
        return get_hub_cloud_status(**status_kwargs)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail={"code": "CLOUD_AUTH_FAILED", "message": str(exc)}) from exc


@router.post("/auth/device/start")
def api_cloud_device_start(body: HubDeviceStartRequest, request: Request) -> Dict[str, Any]:
    _require_cloud_enabled(request)
    transport = _get_transport(request)
    kwargs: Dict[str, Any] = {"cloud_url": resolve_cloud_url(), "device_name": body.device_name}
    if transport is not None:
        kwargs["transport"] = transport
    try:
        return hub_start_device_pair(**kwargs)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail={"code": "DEVICE_START_FAILED", "message": str(exc)}) from exc


@router.post("/auth/device/poll")
def api_cloud_device_poll(
    body: HubDevicePollRequest,
    request: Request,
    store: BrainStore = Depends(get_brain_store),
) -> Dict[str, Any]:
    _require_cloud_enabled(request)
    home_dir = getattr(request.app.state, "home_dir", None)
    transport = _get_transport(request)
    kwargs: Dict[str, Any] = {"cloud_url": resolve_cloud_url(), "code": body.code, "home_dir": home_dir}
    if transport is not None:
        kwargs["transport"] = transport
    try:
        res = hub_poll_device_pair(**kwargs)
        if res.get("status") == "approved":
            st_kwargs: Dict[str, Any] = {"store": store, "home_dir": home_dir, "fetch_remote": True}
            if transport is not None:
                st_kwargs["transport"] = transport
            return {"status": "approved", "cloud": get_hub_cloud_status(**st_kwargs)}
        return {"status": "pending"}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail={"code": "DEVICE_POLL_FAILED", "message": str(exc)}) from exc


@router.post("/sync")
def api_cloud_sync_now(
    body: HubCloudSyncRequest,
    request: Request,
    store: BrainStore = Depends(get_brain_store),
) -> Dict[str, Any]:
    _require_cloud_enabled(request)
    home_dir = getattr(request.app.state, "home_dir", None)
    transport = _get_transport(request)
    kwargs: Dict[str, Any] = {"store": store, "space_id": body.space_id, "home_dir": home_dir}
    if transport is not None:
        kwargs["transport"] = transport
    try:
        return run_cloud_sync(**kwargs)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail={"code": "CLOUD_SYNC_FAILED", "message": str(exc)}) from exc


@router.post("/restore")
def api_cloud_restore_roaming(request: Request) -> Dict[str, Any]:
    _require_cloud_enabled(request)
    home_dir = getattr(request.app.state, "home_dir", None)
    transport = _get_transport(request)
    kwargs: Dict[str, Any] = {"home_dir": home_dir}
    if transport is not None:
        kwargs["transport"] = transport
    try:
        return restore_roaming_setup(**kwargs)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail={"code": "CLOUD_RESTORE_FAILED", "message": str(exc)}) from exc


@router.post("/logout")
def api_cloud_logout(
    request: Request,
    store: BrainStore = Depends(get_brain_store),
) -> Dict[str, Any]:
    home_dir = getattr(request.app.state, "home_dir", None)
    switch_to_local_only_mode(disconnect_existing=True, home_dir=home_dir)
    return get_hub_cloud_status(store=store, home_dir=home_dir, fetch_remote=False)

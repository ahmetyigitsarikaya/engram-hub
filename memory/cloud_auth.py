#!/usr/bin/env python3
"""
Local Hub Cloud Authentication, Device Pairing & Local-Only Mode Helpers (`memory/cloud_auth.py`).

Supports:
- Respectful Local-Only Mode (`mode_choice = 'local_only'`) with zero network traffic.
- Morbi Account email/password login & registration (issuing scoped `mrb_dev_...` device token).
- 8-char browser device pairing (`start` + `poll`) directly from the local Hub UI.
"""

from __future__ import annotations

import json
import os
import platform
import urllib.parse
from pathlib import Path
from typing import Any, Dict, Optional

from memory.brain_store import BrainStore, utc_now_iso
from memory.cloud_sync import (
    DEFAULT_CLOUD_URL,
    resolve_cloud_url,
    TransportFn,
    _urllib_transport,
    clear_cloud_credentials,
    load_cloud_credentials,
    save_cloud_credentials,
)


def _prefs_file_path(home_dir: Optional[Path] = None) -> Path:
    base = (home_dir or Path.home()).expanduser().resolve()
    return base / ".agent-brain" / "cloud_mode.json"


def validate_cloud_base_url(raw_url: str) -> str:
    cleaned = (raw_url or DEFAULT_CLOUD_URL).strip().rstrip("/")
    parsed = urllib.parse.urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    if not host or parsed.username or parsed.password:
        raise ValueError("Geçersiz Morbi Cloud sunucu adresi.")
    if host == "169.254.169.254":
        raise ValueError("Metadata IP adresine bağlanılamaz.")
    if parsed.scheme == "https":
        return cleaned
    if parsed.scheme == "http" and host in {"127.0.0.1", "localhost", "testserver"}:
        return cleaned
    raise ValueError("Morbi Cloud adresi HTTPS (veya yerel test için localhost/127.0.0.1) olmalıdır.")


def load_cloud_mode_prefs(home_dir: Optional[Path] = None) -> Dict[str, Any]:
    path = _prefs_file_path(home_dir)
    if not path.exists():
        return {"mode_choice": "unselected", "preferred_cloud_url": DEFAULT_CLOUD_URL}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {"mode_choice": "unselected"}
    except (OSError, json.JSONDecodeError):
        return {"mode_choice": "unselected", "preferred_cloud_url": DEFAULT_CLOUD_URL}


def save_cloud_mode_prefs(
    *,
    mode_choice: str,
    preferred_cloud_url: str = DEFAULT_CLOUD_URL,
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    if mode_choice not in {"unselected", "local_only", "cloud_connected"}:
        raise ValueError("Geçersiz çalışma modu.")
    path = _prefs_file_path(home_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "mode_choice": mode_choice,
        "preferred_cloud_url": validate_cloud_base_url(preferred_cloud_url),
        "updated_at": utc_now_iso(),
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return payload


def get_local_sync_counts(store: BrainStore) -> Dict[str, int]:
    with store._connect() as conn:
        total_mem = int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
        total_lnk = int(conn.execute("SELECT COUNT(*) FROM memory_links").fetchone()[0])
        synced_mem = int(
            conn.execute("SELECT COUNT(*) FROM cloud_sync_meta WHERE sync_status = 'synced'").fetchone()[0]
        )
        paused_mem = int(
            conn.execute("SELECT COUNT(*) FROM cloud_sync_meta WHERE sync_status = 'quota_paused'").fetchone()[0]
        )
    pending_mem = max(0, total_mem - synced_mem - paused_mem)
    return {
        "total_local_memories": total_mem,
        "total_local_links": total_lnk,
        "synced_memories": synced_mem,
        "pending_memories": pending_mem,
        "quota_paused_memories": paused_mem,
    }


def get_hub_cloud_status(
    *,
    store: BrainStore,
    home_dir: Optional[Path] = None,
    fetch_remote: bool = False,
    transport: TransportFn = _urllib_transport,
) -> Dict[str, Any]:
    prefs = load_cloud_mode_prefs(home_dir)
    creds = load_cloud_credentials(home_dir)
    token = str(creds.get("device_token") or "")
    cloud_url = resolve_cloud_url()
    counts = get_local_sync_counts(store)

    if not token:
        mode = str(prefs.get("mode_choice") or "unselected")
        if mode == "cloud_connected":
            mode = "local_only"
        return {
            "connected": False,
            "mode_choice": mode,
            "cloud_url": cloud_url,
            "account_email": "",
            "local_counts": counts,
            "remote": None,
        }

    out: Dict[str, Any] = {
        "connected": True,
        "mode_choice": "cloud_connected",
        "cloud_url": cloud_url,
        "account_email": str(creds.get("account_email") or ""),
        "local_counts": counts,
        "remote": None,
    }
    if fetch_remote:
        try:
            ov = transport("GET", f"{cloud_url}/api/v1/engram/overview", None, token)
            me = transport("GET", f"{cloud_url}/api/v1/auth/me", None, token)
            out["remote"] = {
                "reachable": True,
                "user": me.get("user"),
                "entitlements": ov.get("entitlements"),
                "spaces": ov.get("spaces", []),
                "organizations": ov.get("organizations", []),
                "roaming": ov.get("roaming"),
            }
            if me.get("user", {}).get("email"):
                out["account_email"] = str(me["user"]["email"])
        except Exception as exc:
            out["remote"] = {
                "reachable": False,
                "offline_message": str(exc),
            }
    return out


def switch_to_local_only_mode(
    *,
    disconnect_existing: bool = False,
    home_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    prefs = load_cloud_mode_prefs(home_dir)
    if disconnect_existing:
        clear_cloud_credentials(home_dir)
    saved = save_cloud_mode_prefs(
        mode_choice="local_only",
        preferred_cloud_url=str(prefs.get("preferred_cloud_url") or DEFAULT_CLOUD_URL),
        home_dir=home_dir,
    )
    return {"ok": True, **saved}


def hub_login_or_register(
    *,
    cloud_url: str,
    email: str,
    password: str,
    register: bool = False,
    display_name: str = "",
    device_name: str = "",
    home_dir: Optional[Path] = None,
    transport: TransportFn = _urllib_transport,
) -> Dict[str, Any]:
    valid_url = validate_cloud_base_url(cloud_url)
    dev_label = (device_name or platform.node() or "engram-hub-local").strip()[:80]
    if register:
        transport(
            "POST",
            f"{valid_url}/api/v1/auth/register",
            {
                "email": email.strip(),
                "display_name": (display_name or email.split("@")[0]).strip(),
                "password": password,
            },
            "",
        )
    login_res = transport(
        "POST",
        f"{valid_url}/api/v1/auth/login",
        {
            "email": email.strip(),
            "password": password,
            "device_name": dev_label,
        },
        "",
    )
    dev_token = str(login_res.get("device_token") or login_res.get("access_token") or "")
    if not dev_token:
        raise RuntimeError("Morbi sunucusu cihaz anahtarı döndürmedi.")
    user_email = str((login_res.get("user") or {}).get("email") or email.strip())
    save_cloud_credentials(
        cloud_url=valid_url,
        device_token=dev_token,
        account_email=user_email,
        home_dir=home_dir,
    )
    save_cloud_mode_prefs(
        mode_choice="cloud_connected",
        preferred_cloud_url=valid_url,
        home_dir=home_dir,
    )
    return {"ok": True, "user": login_res.get("user"), "cloud_url": valid_url}


def hub_start_device_pair(
    *,
    cloud_url: str,
    device_name: str = "",
    transport: TransportFn = _urllib_transport,
) -> Dict[str, Any]:
    valid_url = validate_cloud_base_url(cloud_url)
    dev_label = (device_name or platform.node() or "engram-hub-local").strip()[:80]
    started = transport(
        "POST",
        f"{valid_url}/api/v1/auth/device/start",
        {"device_name": dev_label, "platform": platform.system().lower()},
        "",
    )
    return {
        "code": started["code"],
        "approve_url": f"{valid_url}{started['verification_path']}",
        "expires_in": started["expires_in"],
        "cloud_url": valid_url,
    }


def hub_poll_device_pair(
    *,
    cloud_url: str,
    code: str,
    home_dir: Optional[Path] = None,
    transport: TransportFn = _urllib_transport,
) -> Dict[str, Any]:
    valid_url = validate_cloud_base_url(cloud_url)
    polled = transport(
        "POST",
        f"{valid_url}/api/v1/auth/device/poll",
        {"code": code.strip().upper()},
        "",
    )
    if polled.get("status") == "approved" and polled.get("device_token"):
        save_cloud_credentials(
            cloud_url=valid_url,
            device_token=str(polled["device_token"]),
            account_email=str(polled.get("account_email") or ""),
            home_dir=home_dir,
        )
        save_cloud_mode_prefs(
            mode_choice="cloud_connected",
            preferred_cloud_url=valid_url,
            home_dir=home_dir,
        )
        return {
            "status": "approved",
            "account_email": polled.get("account_email", ""),
            "display_name": polled.get("display_name", ""),
        }
    return {"status": "pending"}

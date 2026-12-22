#!/usr/bin/env python3
"""
Morbi Account & Engram Cloud Delta Sync + Market Roaming Client (`memory/cloud_sync.py`).

Guarantees:
- 100% optional & offline-first: zero network calls unless user runs `engram_cli.py cloud ...`.
- Stores scoped `mrb_dev_...` token strictly in `~/.agent-brain/secrets.json` (protected by PathAccessPolicy).
- Soft-quota handling: records exceeding cloud plan quota remain intact in local `brain.db`
  with `sync_status = 'quota_paused'`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from memory.brain_store import BrainStore, normalize_list, utc_now_iso

# FUTURE(self-hosted-cloud): Cloud sync is intentionally disabled by default so
# engram-hub operates 100% local-first with zero external server connections.
# Future releases will allow users to connect their own self-hosted sync server.
CLOUD_SYNC_ENABLED = False
DEFAULT_CLOUD_URL = ""
HTTP_TIMEOUT_SECONDS = 12.0


def is_cloud_sync_enabled() -> bool:
    return CLOUD_SYNC_ENABLED or os.environ.get("ENGRAM_EXPERIMENTAL_CLOUD", "").strip() == "1"


def resolve_cloud_url() -> str:
    """Resolve user-configured self-hosted sync server URL (empty when local-only)."""
    override = os.environ.get("ENGRAM_CLOUD_URL", "").strip()
    return (override or DEFAULT_CLOUD_URL).rstrip("/")

TransportFn = Callable[[str, str, Optional[Dict[str, Any]], str], Dict[str, Any]]


def _secrets_file_path(home_dir: Optional[Path] = None) -> Path:
    base = (home_dir or Path.home()).expanduser().resolve()
    return base / ".agent-brain" / "secrets.json"


def _sync_cursor_path(home_dir: Optional[Path] = None) -> Path:
    base = (home_dir or Path.home()).expanduser().resolve()
    return base / ".agent-brain" / "cloud_cursor.json"


def load_cloud_credentials(home_dir: Optional[Path] = None) -> Dict[str, Any]:
    path = _secrets_file_path(home_dir)
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        return raw.get("morbi_cloud", {}) if isinstance(raw, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_cloud_credentials(
    *,
    cloud_url: str,
    device_token: str,
    account_email: str = "",
    home_dir: Optional[Path] = None,
) -> Path:
    path = _secrets_file_path(home_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: Dict[str, Any] = {}
    if path.exists():
        try:
            parsed = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(parsed, dict):
                existing = parsed
        except (OSError, json.JSONDecodeError):
            existing = {}

    existing["morbi_cloud"] = {
        "cloud_url": cloud_url.rstrip("/"),
        "device_token": device_token,
        "account_email": account_email,
        "updated_at": utc_now_iso(),
    }
    path.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def clear_cloud_credentials(home_dir: Optional[Path] = None) -> None:
    path = _secrets_file_path(home_dir)
    if not path.exists():
        return
    try:
        parsed = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(parsed, dict) and "morbi_cloud" in parsed:
            parsed.pop("morbi_cloud", None)
            path.write_text(json.dumps(parsed, indent=2, ensure_ascii=False), encoding="utf-8")
    except (OSError, json.JSONDecodeError):
        pass


CLOUD_USER_AGENT = "engram-hub/2.5.1"


def _extract_http_error_message(err_raw: str, status_code: int) -> str:
    try:
        err_json = json.loads(err_raw)
    except json.JSONDecodeError:
        return err_raw.strip() or f"HTTP {status_code}"
    if isinstance(err_json, dict):
        detail = err_json.get("detail")
        if isinstance(detail, dict) and detail.get("message"):
            return str(detail["message"])
        if isinstance(detail, str) and detail.strip():
            return detail.strip()
        if isinstance(detail, list) and detail:
            first = detail[0]
            if isinstance(first, dict) and first.get("msg"):
                return str(first["msg"])
        if err_json.get("message"):
            return str(err_json["message"])
        if err_json.get("title"):
            return str(err_json["title"])
    return str(err_json) if err_json else f"HTTP {status_code}"


def _urllib_transport(
    method: str,
    url: str,
    payload: Optional[Dict[str, Any]],
    token: str,
) -> Dict[str, Any]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"https", "http"}:
        raise ValueError("Unsupported cloud URL scheme.")
    body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/json",
        "User-Agent": CLOUD_USER_AGENT,
    }
    if body_bytes is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=body_bytes, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SECONDS) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err_raw = exc.read().decode("utf-8", errors="replace")
        msg = _extract_http_error_message(err_raw, exc.code)
        raise RuntimeError(f"Morbi Cloud error ({exc.code}): {msg}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Morbi Cloud bağlantı hatası: {exc.reason}") from exc


def _memory_fingerprint(row: Dict[str, Any]) -> str:
    canonical = json.dumps(
        {
            "p": row["project_name"],
            "t": row["title"],
            "c": row["category"],
            "g": row["tags"],
            "s": row["summary"],
            "b": row["content"],
            "k": row["code_snippet"],
            "f": row["source_files"],
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _collect_local_deltas(
    store: BrainStore,
    space_id: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    memories_out: List[Dict[str, Any]] = []
    links_out: List[Dict[str, Any]] = []
    now = utc_now_iso()

    with store._connect() as conn:
        rows = conn.execute("SELECT * FROM memories ORDER BY id ASC").fetchall()
        id_to_uuid: Dict[int, str] = {}
        for r in rows:
            mid = int(r["id"])
            row_dict = {
                "project_name": str(r["project_name"]),
                "title": str(r["title"]),
                "category": str(r["category"]),
                "tags": normalize_list(r["tags"]),
                "summary": str(r["summary"]),
                "content": str(r["content"]),
                "code_snippet": str(r["code_snippet"]),
                "source_files": normalize_list(r["source_files"]),
                "updated_at": str(r["updated_at"]),
            }
            fp = _memory_fingerprint(row_dict)
            meta = conn.execute(
                "SELECT sync_uuid, revision, content_hash, sync_status, space_id FROM cloud_sync_meta WHERE memory_id = ?",
                (mid,),
            ).fetchone()
            if meta is None:
                suuid = f"mem_{uuid.uuid4().hex}"
                rev = 1
                conn.execute(
                    """
                    INSERT INTO cloud_sync_meta (memory_id, sync_uuid, space_id, revision, content_hash, sync_status, updated_at)
                    VALUES (?, ?, ?, ?, ?, 'pending', ?)
                    """,
                    (mid, suuid, space_id, rev, fp, now),
                )
                needs_push = True
            else:
                suuid = str(meta["sync_uuid"])
                changed = str(meta["content_hash"]) != fp or str(meta["space_id"]) != space_id
                rev = (int(meta["revision"]) + 1) if changed else int(meta["revision"])
                if changed:
                    conn.execute(
                        """
                        UPDATE cloud_sync_meta
                        SET revision = ?, content_hash = ?, space_id = ?, sync_status = 'pending', updated_at = ?
                        WHERE memory_id = ?
                        """,
                        (rev, fp, space_id, now, mid),
                    )
                needs_push = changed or str(meta["sync_status"]) != "synced"

            id_to_uuid[mid] = suuid
            if needs_push:
                memories_out.append({"sync_uuid": suuid, "revision": rev, **row_dict})

        tomb_rows = conn.execute(
            "SELECT id, entity_uuid, deleted_at FROM cloud_tombstones WHERE entity_type = 'memory' AND synced = 0"
        ).fetchall()
        for tr in tomb_rows:
            memories_out.append(
                {
                    "sync_uuid": str(tr["entity_uuid"]),
                    "project_name": "deleted",
                    "title": "deleted",
                    "category": "architecture",
                    "revision": 999999,
                    "deleted_at": str(tr["deleted_at"]),
                }
            )

        link_rows = conn.execute("SELECT * FROM memory_links ORDER BY id ASC").fetchall()
        for lr in link_rows:
            lid = int(lr["id"])
            src_uuid = id_to_uuid.get(int(lr["source_id"]))
            dst_uuid = id_to_uuid.get(int(lr["target_id"]))
            if not src_uuid or not dst_uuid:
                continue
            lmeta = conn.execute(
                "SELECT link_uuid, revision, sync_status, space_id FROM cloud_link_meta WHERE link_id = ?",
                (lid,),
            ).fetchone()
            if lmeta is None:
                luuid = f"lnk_{uuid.uuid4().hex}"
                lrev = 1
                conn.execute(
                    """
                    INSERT INTO cloud_link_meta (link_id, link_uuid, space_id, revision, sync_status, updated_at)
                    VALUES (?, ?, ?, 1, 'pending', ?)
                    """,
                    (lid, luuid, space_id, now),
                )
                link_needs_push = True
            else:
                luuid = str(lmeta["link_uuid"])
                lrev = int(lmeta["revision"])
                link_needs_push = str(lmeta["sync_status"]) != "synced" or str(lmeta["space_id"]) != space_id

            if link_needs_push:
                links_out.append(
                    {
                        "link_uuid": luuid,
                        "source_sync_uuid": src_uuid,
                        "target_sync_uuid": dst_uuid,
                        "relation": str(lr["relation"]),
                        "note": str(lr["note"]),
                        "revision": lrev,
                    }
                )

    return memories_out, links_out


def _apply_push_receipts(store: BrainStore, space_id: str, receipt: Dict[str, Any]) -> None:
    now = utc_now_iso()
    accepted_m = set(receipt.get("accepted_memories", []))
    paused_m = set(receipt.get("quota_paused_memories", []))
    accepted_l = set(receipt.get("accepted_links", []))
    paused_l = set(receipt.get("quota_paused_links", []))

    with store._connect() as conn:
        for suuid in accepted_m:
            conn.execute(
                "UPDATE cloud_sync_meta SET sync_status = 'synced', space_id = ?, updated_at = ? WHERE sync_uuid = ?",
                (space_id, now, suuid),
            )
            conn.execute(
                "UPDATE cloud_tombstones SET synced = 1 WHERE entity_uuid = ?",
                (suuid,),
            )
        for suuid in paused_m:
            conn.execute(
                "UPDATE cloud_sync_meta SET sync_status = 'quota_paused', updated_at = ? WHERE sync_uuid = ?",
                (now, suuid),
            )
        for luuid in accepted_l:
            conn.execute(
                "UPDATE cloud_link_meta SET sync_status = 'synced', space_id = ?, updated_at = ? WHERE link_uuid = ?",
                (space_id, now, luuid),
            )
        for luuid in paused_l:
            conn.execute(
                "UPDATE cloud_link_meta SET sync_status = 'quota_paused', updated_at = ? WHERE link_uuid = ?",
                (now, luuid),
            )


def _merge_pulled_deltas(store: BrainStore, space_id: str, pulled: Dict[str, Any]) -> Dict[str, int]:
    imported_count = 0
    deleted_count = 0
    all_remote = list(pulled.get("memories", [])) + list(pulled.get("inherited_memories", []))

    for item in all_remote:
        suuid = str(item["sync_uuid"])
        if item.get("deleted_at"):
            with store._connect() as conn:
                meta = conn.execute(
                    "SELECT memory_id FROM cloud_sync_meta WHERE sync_uuid = ?",
                    (suuid,),
                ).fetchone()
            if meta:
                store.delete_memory(int(meta["memory_id"]))
                deleted_count += 1
            continue

        with store._connect() as conn:
            existing_meta = conn.execute(
                "SELECT memory_id, revision FROM cloud_sync_meta WHERE sync_uuid = ?",
                (suuid,),
            ).fetchone()

        if existing_meta and int(existing_meta["revision"]) >= int(item.get("revision", 1)):
            continue

        saved = store.save_memory(
            project_name=item["project_name"],
            title=item["title"],
            category=item.get("category", "architecture"),
            summary=item.get("summary", ""),
            content=item.get("content", ""),
            code_snippet=item.get("code_snippet", ""),
            tags=item.get("tags", []),
            source_files=item.get("source_files", []),
            deduplicate=True,
        )
        mem_obj = saved["memory"]
        fp = _memory_fingerprint(
            {
                "project_name": mem_obj["project_name"],
                "title": mem_obj["title"],
                "category": mem_obj["category"],
                "tags": mem_obj["tags"],
                "summary": mem_obj["summary"],
                "content": mem_obj.get("content", ""),
                "code_snippet": mem_obj.get("code_snippet", ""),
                "source_files": mem_obj["source_files"],
            }
        )
        if not item.get("inherited"):
            with store._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO cloud_sync_meta (
                        memory_id, sync_uuid, space_id, revision, content_hash, sync_status, updated_at
                    ) VALUES (?, ?, ?, ?, ?, 'synced', ?)
                    ON CONFLICT(memory_id) DO UPDATE SET
                        sync_uuid = excluded.sync_uuid,
                        space_id = excluded.space_id,
                        revision = excluded.revision,
                        content_hash = excluded.content_hash,
                        sync_status = 'synced',
                        updated_at = excluded.updated_at
                    """,
                    (
                        int(mem_obj["id"]),
                        suuid,
                        space_id,
                        int(item.get("revision", 1)),
                        fp,
                        utc_now_iso(),
                    ),
                )
        imported_count += 1

    return {"imported_memories": imported_count, "deleted_memories": deleted_count}


def _collect_local_roaming_state(home_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    base = (home_dir or Path.home()).expanduser().resolve()
    state_file = base / ".agent-brain" / "install_state.json"
    if not state_file.exists():
        return None
    try:
        st = json.loads(state_file.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None
    return {
        "active_profile": str(st.get("active_profile") or "all"),
        "installed_packages": list(st.get("installed_packages") or []),
        "disabled_skills": list(st.get("disabled_skills") or []),
        "preferences": {"platform": platform.system().lower()},
    }


def run_cloud_sync(
    *,
    store: Optional[BrainStore] = None,
    space_id: Optional[str] = None,
    home_dir: Optional[Path] = None,
    transport: TransportFn = _urllib_transport,
) -> Dict[str, Any]:
    creds = load_cloud_credentials(home_dir)
    token = str(creds.get("device_token") or "")
    cloud_url = resolve_cloud_url()
    if not token:
        raise RuntimeError("Morbi Cloud oturumu açık değil. Önce `python engram_cli.py cloud login` çalıştırın.")

    brain = store or BrainStore()
    me = transport("GET", f"{cloud_url}/api/v1/auth/me", None, token)
    target_space = space_id or str(me["user"]["personal_space_id"])

    mem_deltas, link_deltas = _collect_local_deltas(brain, target_space)
    push_res = transport(
        "POST",
        f"{cloud_url}/api/v1/engram/sync/push",
        {"space_id": target_space, "memories": mem_deltas, "links": link_deltas},
        token,
    )
    _apply_push_receipts(brain, target_space, push_res)

    cursor_file = _sync_cursor_path(home_dir)
    cursors: Dict[str, Dict[str, int]] = {}
    if cursor_file.exists():
        try:
            cursors = json.loads(cursor_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            cursors = {}
    sp_cur = cursors.get(target_space, {"mem": 0, "lnk": 0})

    pull_url = (
        f"{cloud_url}/api/v1/engram/sync/pull?"
        f"space_id={urllib.parse.quote(target_space)}"
        f"&since_memory_seq={int(sp_cur.get('mem', 0))}"
        f"&since_link_seq={int(sp_cur.get('lnk', 0))}"
    )
    pulled = transport("GET", pull_url, None, token)
    merge_stats = _merge_pulled_deltas(brain, target_space, pulled)

    cursors[target_space] = {
        "mem": int(pulled.get("cursor_memory_seq", 0)),
        "lnk": int(pulled.get("cursor_link_seq", 0)),
    }
    cursor_file.parent.mkdir(parents=True, exist_ok=True)
    cursor_file.write_text(json.dumps(cursors, indent=2), encoding="utf-8")

    roaming_local = _collect_local_roaming_state(home_dir)
    if roaming_local is not None:
        roaming_res = transport("PUT", f"{cloud_url}/api/v1/engram/roaming", roaming_local, token)
    else:
        roaming_res = transport("GET", f"{cloud_url}/api/v1/engram/roaming", None, token)

    return {
        "ok": True,
        "account": me["user"]["email"],
        "plan": (me.get("engram", {}).get("plan") or {}).get("slug", "engram-free"),
        "space_id": target_space,
        "pushed": {
            "accepted_memories": len(push_res.get("accepted_memories", [])),
            "quota_paused_memories": len(push_res.get("quota_paused_memories", [])),
            "accepted_links": len(push_res.get("accepted_links", [])),
            "quota_paused_links": len(push_res.get("quota_paused_links", [])),
        },
        "pulled": merge_stats,
        "enforced_policies": pulled.get("enforced_policies", []),
        "quota_state": push_res.get("quota_state", {}),
        "roaming_revision": roaming_res.get("revision", 0),
    }


def restore_roaming_setup(
    *,
    home_dir: Optional[Path] = None,
    transport: TransportFn = _urllib_transport,
) -> Dict[str, Any]:
    creds = load_cloud_credentials(home_dir)
    token = str(creds.get("device_token") or "")
    cloud_url = resolve_cloud_url()
    if not token:
        raise RuntimeError("Morbi Cloud oturumu açık değil.")

    manifest = transport("GET", f"{cloud_url}/api/v1/engram/roaming", None, token)
    base = (home_dir or Path.home()).expanduser().resolve()
    state_file = base / ".agent-brain" / "install_state.json"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_obj: Dict[str, Any] = {}
    if state_file.exists():
        try:
            state_obj = json.loads(state_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            state_obj = {}

    state_obj["active_profile"] = manifest.get("active_profile", "all")
    state_obj["installed_packages"] = manifest.get("installed_packages", [])
    state_obj["disabled_skills"] = manifest.get("disabled_skills", [])
    state_obj["restored_from_morbi_at"] = utc_now_iso()
    state_file.write_text(json.dumps(state_obj, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "ok": True,
        "restored_profile": state_obj["active_profile"],
        "installed_packages_count": len(state_obj["installed_packages"]),
        "disabled_skills_count": len(state_obj["disabled_skills"]),
        "revision": manifest.get("revision", 0),
    }


def main(argv: Optional[List[str]] = None) -> int:
    # FUTURE(self-hosted-cloud): Keep CLI surface dormant until BYO-server support ships.
    if not is_cloud_sync_enabled():
        print(
            json.dumps(
                {
                    "ok": False,
                    "code": "CLOUD_DISABLED_LOCAL_ONLY",
                    "message": (
                        "Cloud sync is currently disabled; engram-hub runs in 100% local-first mode. "
                        "Self-hosted BYO-server sync is reserved for a future release."
                    ),
                },
                indent=2,
            )
        )
        return 0

    parser = argparse.ArgumentParser(prog="engram_cli.py cloud", description="Self-Hosted Cloud Sync (Future)")
    sub = parser.add_subparsers(dest="subcmd", required=True)

    p_login = sub.add_parser("login", help="Pair this workstation with a self-hosted sync server via 8-char code")
    p_login.add_argument("--url", default=DEFAULT_CLOUD_URL, help="Self-hosted sync server URL")
    p_login.add_argument("--device-name", default=platform.node() or "engram-workstation")
    p_login.add_argument("--no-wait", action="store_true", help="Print device code and exit without polling")

    sub.add_parser("status", help="Show active Morbi Account, plan quotas, and local sync status")

    p_sync = sub.add_parser("sync", help="Delta-sync local memories, links, and Market setup with Engram Cloud")
    p_sync.add_argument("--space", default=None, help="Optional Team/Company BrainSpace ID")

    sub.add_parser("restore", help="Restore Market packages & active profile from your Morbi Account")
    sub.add_parser("logout", help="Remove local Morbi Cloud device credentials")

    args = parser.parse_args(argv)

    if args.subcmd == "logout":
        clear_cloud_credentials()
        print(json.dumps({"ok": True, "message": "Local Morbi Cloud credentials cleared."}, indent=2))
        return 0

    if args.subcmd == "login":
        cloud_url = args.url.rstrip("/")
        started = _urllib_transport(
            "POST",
            f"{cloud_url}/api/v1/auth/device/start",
            {"device_name": args.device_name, "platform": platform.system().lower()},
            "",
        )
        verify_url = f"{cloud_url}{started['verification_path']}"
        print(
            json.dumps(
                {
                    "code": started["code"],
                    "approve_url": verify_url,
                    "expires_in": started["expires_in"],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        if args.no_wait:
            return 0
        deadline = time.time() + int(started["expires_in"])
        while time.time() < deadline:
            time.sleep(2.5)
            polled = _urllib_transport(
                "POST",
                f"{cloud_url}/api/v1/auth/device/poll",
                {"code": started["code"]},
                "",
            )
            if polled.get("status") == "approved" and polled.get("device_token"):
                save_cloud_credentials(
                    cloud_url=cloud_url,
                    device_token=polled["device_token"],
                    account_email=polled.get("account_email", ""),
                )
                print(
                    json.dumps(
                        {"ok": True, "account_email": polled.get("account_email"), "cloud_url": cloud_url},
                        indent=2,
                        ensure_ascii=False,
                    )
                )
                return 0
        print(json.dumps({"ok": False, "error": "Device pairing timed out."}))
        return 1

    if args.subcmd == "status":
        creds = load_cloud_credentials()
        if not creds.get("device_token"):
            print(json.dumps({"connected": False, "mode": "local_only_unlimited"}, indent=2))
            return 0
        cloud_url = resolve_cloud_url()
        me = _urllib_transport("GET", f"{cloud_url}/api/v1/auth/me", None, creds["device_token"])
        print(json.dumps({"connected": True, "cloud_url": cloud_url, **me}, indent=2, ensure_ascii=False))
        return 0

    if args.subcmd == "sync":
        res = run_cloud_sync(space_id=args.space)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.subcmd == "restore":
        res = restore_roaming_setup()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())

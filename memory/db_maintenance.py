#!/usr/bin/env python3
"""
SQLite Maintenance, Schema Migrations, WAL-Safe Backups, Import/Export & Telemetry
Helpers for `agent-brain` (`memory/db_maintenance.py`).
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from memory.semantic_search import (
    backup_sqlite_db,
    normalize_text,
    redact_write_secrets,
    restore_sqlite_db,
    rotate_backups,
)

SCHEMA_USER_VERSION = 3

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_name TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '[]',
    summary TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    code_snippet TEXT NOT NULL DEFAULT '',
    source_files TEXT NOT NULL DEFAULT '[]',
    usage_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    normalized_project TEXT NOT NULL DEFAULT '',
    normalized_title TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_memories_project
    ON memories(normalized_project);
CREATE INDEX IF NOT EXISTS idx_memories_category
    ON memories(category);
CREATE INDEX IF NOT EXISTS idx_memories_proj_title
    ON memories(normalized_project, normalized_title);

CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
    memory_id UNINDEXED,
    project_norm,
    title_norm,
    category_norm,
    tags_norm,
    summary_norm,
    content_norm,
    code_norm,
    tokenize = 'unicode61'
);

CREATE TABLE IF NOT EXISTS memory_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL,
    target_id INTEGER NOT NULL,
    relation TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES memories(id) ON DELETE CASCADE,
    FOREIGN KEY (target_id) REFERENCES memories(id) ON DELETE CASCADE,
    UNIQUE (source_id, target_id, relation)
);

CREATE INDEX IF NOT EXISTS idx_links_source ON memory_links(source_id);
CREATE INDEX IF NOT EXISTS idx_links_target ON memory_links(target_id);

CREATE TABLE IF NOT EXISTS audit_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_name TEXT NOT NULL,
    target_path TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'quick',
    score INTEGER NOT NULL,
    summary_json TEXT NOT NULL DEFAULT '{}',
    auditors_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_runs_project
    ON audit_runs(project_name, created_at DESC);
"""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _dedupe_strs(items: Iterable[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _norm_list(value: Optional[Union[str, Sequence[str]]]) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return []
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return _dedupe_strs([str(x).strip() for x in parsed if str(x).strip()])
            except json.JSONDecodeError:
                pass
        return _dedupe_strs([p.strip() for p in re.split(r"[,;\n]+", raw) if p.strip()])
    return _dedupe_strs([str(x).strip() for x in value if str(x).strip()])


def _migrate_to_v1(conn: sqlite3.Connection) -> None:
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_proj_cat ON memories(normalized_project, category)")


def _migrate_to_v2(conn: sqlite3.Connection) -> None:
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_runs_project ON audit_runs(project_name, created_at DESC)")


def _migrate_to_v3(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS cloud_sync_meta (
            memory_id INTEGER PRIMARY KEY,
            sync_uuid TEXT NOT NULL UNIQUE,
            space_id TEXT NOT NULL DEFAULT '',
            revision INTEGER NOT NULL DEFAULT 1,
            content_hash TEXT NOT NULL DEFAULT '',
            sync_status TEXT NOT NULL DEFAULT 'pending',
            updated_at TEXT NOT NULL,
            FOREIGN KEY (memory_id) REFERENCES memories(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS cloud_link_meta (
            link_id INTEGER PRIMARY KEY,
            link_uuid TEXT NOT NULL UNIQUE,
            space_id TEXT NOT NULL DEFAULT '',
            revision INTEGER NOT NULL DEFAULT 1,
            sync_status TEXT NOT NULL DEFAULT 'pending',
            updated_at TEXT NOT NULL,
            FOREIGN KEY (link_id) REFERENCES memory_links(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS cloud_tombstones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT NOT NULL,
            entity_uuid TEXT NOT NULL,
            space_id TEXT NOT NULL DEFAULT '',
            source_sync_uuid TEXT NOT NULL DEFAULT '',
            target_sync_uuid TEXT NOT NULL DEFAULT '',
            relation TEXT NOT NULL DEFAULT 'related_to',
            deleted_at TEXT NOT NULL,
            synced INTEGER NOT NULL DEFAULT 0
        );

        CREATE TRIGGER IF NOT EXISTS trg_memories_cloud_tombstone
        BEFORE DELETE ON memories
        BEGIN
            INSERT INTO cloud_tombstones (entity_type, entity_uuid, space_id, deleted_at, synced)
            SELECT 'memory', sync_uuid, space_id, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), 0
            FROM cloud_sync_meta
            WHERE memory_id = OLD.id AND sync_status = 'synced';
        END;
        """
    )


MIGRATIONS: Tuple[Tuple[int, Callable[[sqlite3.Connection], None]], ...] = (
    (1, _migrate_to_v1),
    (2, _migrate_to_v2),
    (3, _migrate_to_v3),
)


def init_schema_and_migrate(conn: sqlite3.Connection) -> None:
    """Create baseline tables/FTS5 indexes and apply ordered forward migrations."""
    conn.executescript(SCHEMA_SQL)
    cur_ver = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if cur_ver > SCHEMA_USER_VERSION:
        raise ValueError(
            f"Database schema version {cur_ver} is newer than supported version {SCHEMA_USER_VERSION}; refusing to open."
        )
    for target_ver, mig_fn in MIGRATIONS:
        if cur_ver < target_ver:
            mig_fn(conn)
            conn.execute(f"PRAGMA user_version = {target_ver}")
            cur_ver = target_ver


def insert_audit_run(
    conn: sqlite3.Connection,
    *,
    project_name: str,
    target_path: str,
    mode: str,
    score: int,
    summary: Dict[str, Any],
    auditors_run: Sequence[str],
) -> Dict[str, Any]:
    now = _utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO audit_runs (
            project_name, target_path, mode, score, summary_json, auditors_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_name.strip() or "unknown",
            str(target_path),
            mode,
            int(score),
            json.dumps(summary, ensure_ascii=False),
            json.dumps(list(auditors_run), ensure_ascii=False),
            now,
        ),
    )
    return {
        "id": int(cur.lastrowid),
        "project_name": project_name,
        "target_path": str(target_path),
        "mode": mode,
        "score": int(score),
        "summary": summary,
        "auditors_run": list(auditors_run),
        "created_at": now,
    }


def query_audit_history(
    conn: sqlite3.Connection,
    *,
    project_name: Optional[str] = None,
    limit: int = 30,
) -> List[Dict[str, Any]]:
    proj_like = f"%{project_name.strip().lower()}%" if project_name else None
    rows = conn.execute(
        "SELECT * FROM audit_runs WHERE (? IS NULL OR LOWER(project_name) LIKE ?) ORDER BY id DESC LIMIT ?",
        [proj_like, proj_like, max(1, int(limit))],
    ).fetchall()
    return [
        {
            "id": int(r["id"]),
            "project_name": r["project_name"],
            "target_path": r["target_path"],
            "mode": r["mode"],
            "score": int(r["score"]),
            "summary": json.loads(r["summary_json"] or "{}"),
            "auditors_run": json.loads(r["auditors_json"] or "[]"),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def query_telemetry_payload(conn: sqlite3.Connection) -> Dict[str, Any]:
    total_mem = int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
    total_links = int(conn.execute("SELECT COUNT(*) FROM memory_links").fetchone()[0])
    total_audits = int(conn.execute("SELECT COUNT(*) FROM audit_runs").fetchone()[0])
    cat_rows = conn.execute("SELECT category, COUNT(*) AS c FROM memories GROUP BY category ORDER BY c DESC").fetchall()
    top_mem_rows = conn.execute(
        "SELECT id, project_name, title, category, usage_count, updated_at "
        "FROM memories ORDER BY usage_count DESC, updated_at DESC LIMIT 8"
    ).fetchall()
    bp_count = int(conn.execute("SELECT COUNT(*) FROM memories WHERE LOWER(tags) LIKE '%\"blueprint\"%'").fetchone()[0])
    audit_rows = conn.execute(
        "SELECT project_name, mode, score, summary_json, created_at FROM audit_runs ORDER BY id DESC LIMIT 20"
    ).fetchall()

    severity_totals = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
    recent_scores: List[Dict[str, Any]] = []
    for r in audit_rows:
        summ = json.loads(r["summary_json"] or "{}")
        for k in severity_totals:
            severity_totals[k] += int(summ.get(k, 0))
        recent_scores.append({
            "project_name": r["project_name"],
            "mode": r["mode"],
            "score": int(r["score"]),
            "created_at": r["created_at"],
        })

    avg_score = round(sum(x["score"] for x in recent_scores) / len(recent_scores), 1) if recent_scores else None
    return {
        "total_memories": total_mem,
        "total_links": total_links,
        "total_blueprints": bp_count,
        "total_audit_runs": total_audits,
        "average_audit_score": avg_score,
        "audit_severity_totals": severity_totals,
        "categories": {r["category"]: int(r["c"]) for r in cat_rows},
        "top_memories": [
            {
                "id": int(r["id"]),
                "project_name": r["project_name"],
                "title": r["title"],
                "category": r["category"],
                "usage_count": int(r["usage_count"]),
                "updated_at": r["updated_at"],
            }
            for r in top_mem_rows
        ],
        "recent_audits": list(reversed(recent_scores)),
    }


def query_stats_payload(conn: sqlite3.Connection, db_path: Union[str, Path]) -> Dict[str, Any]:
    total = int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
    links = int(conn.execute("SELECT COUNT(*) FROM memory_links").fetchone()[0])
    by_cat = {
        r["category"]: int(r["cnt"])
        for r in conn.execute(
            "SELECT category, COUNT(*) AS cnt FROM memories GROUP BY category ORDER BY cnt DESC"
        ).fetchall()
    }
    by_proj = {
        r["project_name"]: int(r["cnt"])
        for r in conn.execute(
            "SELECT project_name, COUNT(*) AS cnt FROM memories GROUP BY project_name ORDER BY cnt DESC"
        ).fetchall()
    }
    audit_count = int(conn.execute("SELECT COUNT(*) FROM audit_runs").fetchone()[0])
    return {
        "db_path": str(db_path),
        "total_memories": total,
        "total_links": links,
        "total_audit_runs": audit_count,
        "by_category": by_cat,
        "by_project": by_proj,
    }


def build_export_payload(
    store: Any,
    conn: sqlite3.Connection,
    output_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    memories = [
        store._row_to_dict(r, include_content=True)
        for r in conn.execute("SELECT * FROM memories ORDER BY id ASC").fetchall()
    ]
    links = [
        dict(r)
        for r in conn.execute(
            "SELECT source_id, target_id, relation, note, created_at FROM memory_links ORDER BY id ASC"
        ).fetchall()
    ]
    payload = {
        "schema_version": 1,
        "exported_at": _utc_now_iso(),
        "memories": memories,
        "links": links,
    }
    if output_path is not None:
        p = Path(output_path).expanduser().resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def validate_import_payload(
    source: Union[str, Path, Dict[str, Any]],
    *,
    validate_category_fn: Callable[[str], str],
    valid_relations: Sequence[str],
    max_tags: int,
    max_files: int,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    payload = source if isinstance(source, dict) else json.loads(
        Path(source).expanduser().resolve().read_text(encoding="utf-8")
    )
    if not isinstance(payload, dict):
        raise ValueError("Import payload must be a JSON object.")
    sv = payload.get("schema_version", 1)
    if sv not in (1, 2):
        raise ValueError(f"Unsupported import schema_version: {sv}")

    memories_in = payload.get("memories", [])
    links_in = payload.get("links", [])
    if not isinstance(memories_in, list) or not isinstance(links_in, list):
        raise ValueError("'memories' and 'links' must be lists.")

    validated_mems: List[Dict[str, Any]] = []
    for idx, m in enumerate(memories_in):
        if not isinstance(m, dict):
            raise ValueError(f"Memory entry #{idx} must be an object.")
        proj = str(m.get("project_name") or "").strip()
        ttl = str(m.get("title") or "").strip()
        if not proj or not ttl:
            raise ValueError(f"Memory entry #{idx} missing required 'project_name' or 'title'.")
        validated_mems.append({
            "old_id": m.get("id"),
            "project_name": proj,
            "title": ttl,
            "category": validate_category_fn(str(m.get("category") or "")),
            "summary": str(m.get("summary") or ""),
            "content": str(m.get("content") or ""),
            "code_snippet": str(m.get("code_snippet") or ""),
            "tags": _norm_list(m.get("tags", []))[:max_tags],
            "source_files": _norm_list(m.get("source_files", []))[:max_files],
        })

    for idx, lk in enumerate(links_in):
        if not isinstance(lk, dict) or "source_id" not in lk or "target_id" not in lk:
            raise ValueError(f"Link entry #{idx} missing 'source_id' or 'target_id'.")
        rel = str(lk.get("relation", "related_to")).strip().lower()
        if rel not in valid_relations:
            raise ValueError(f"Link entry #{idx} has invalid relation '{rel}'.")

    return validated_mems, links_in


def apply_import_records(
    store: Any,
    conn: sqlite3.Connection,
    validated_mems: List[Dict[str, Any]],
    links_in: List[Dict[str, Any]],
) -> Dict[str, int]:
    id_map: Dict[int, int] = {}
    created = updated = links_imported = 0
    now = _utc_now_iso()

    for m in validated_mems:
        norm_proj = normalize_text(m["project_name"])
        norm_title = normalize_text(m["title"])
        summary = redact_write_secrets(m["summary"])
        content = redact_write_secrets(m["content"])
        code_snip = redact_write_secrets(m["code_snippet"])
        dup = store._find_duplicate(conn, norm_proj, norm_title, m["category"], summary)
        if dup is not None:
            merged_tags = _dedupe_strs(_norm_list(dup["tags"]) + m["tags"])
            merged_files = _dedupe_strs(_norm_list(dup["source_files"]) + m["source_files"])
            conn.execute(
                """
                UPDATE memories
                SET title = ?, category = ?, tags = ?, summary = ?, content = ?,
                    code_snippet = ?, source_files = ?, updated_at = ?, normalized_title = ?
                WHERE id = ?
                """,
                (
                    m["title"], m["category"], json.dumps(merged_tags, ensure_ascii=False),
                    summary or dup["summary"], content or dup["content"],
                    code_snip if code_snip.strip() else dup["code_snippet"],
                    json.dumps(merged_files, ensure_ascii=False), now, norm_title, dup["id"],
                ),
            )
            new_id = int(dup["id"])
            updated += 1
        else:
            cur = conn.execute(
                """
                INSERT INTO memories (
                    project_name, title, category, tags, summary, content,
                    code_snippet, source_files, usage_count, created_at, updated_at,
                    normalized_project, normalized_title
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?)
                """,
                (
                    m["project_name"], m["title"], m["category"],
                    json.dumps(m["tags"], ensure_ascii=False), summary, content, code_snip,
                    json.dumps(m["source_files"], ensure_ascii=False), now, now, norm_proj, norm_title,
                ),
            )
            new_id = int(cur.lastrowid)
            created += 1
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (new_id,)).fetchone()
        store._sync_fts(conn, store._row_to_dict(row, include_content=True))
        if m["old_id"] is not None:
            id_map[int(m["old_id"])] = new_id

    for lk in links_in:
        src = id_map.get(int(lk["source_id"]))
        dst = id_map.get(int(lk["target_id"]))
        if src and dst and src != dst:
            rel = str(lk.get("relation", "related_to")).strip().lower()
            conn.execute(
                """
                INSERT INTO memory_links (source_id, target_id, relation, note, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(source_id, target_id, relation) DO UPDATE SET note = excluded.note
                """,
                (src, dst, rel, str(lk.get("note") or "").strip(), now),
            )
            links_imported += 1

    return {"created": created, "updated": updated, "links_imported": links_imported}

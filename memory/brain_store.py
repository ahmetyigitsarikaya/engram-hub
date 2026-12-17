#!/usr/bin/env python3
"""
SQLite + FTS5 (BM25) Persistent Cross-Project Memory Engine (agent-brain).

Features:
- Centralized DB via BRAIN_DB_PATH env var (default: ~/.agent-brain/brain.db)
- Turkish + English diacritic normalization for resilient bilingual search
- FTS5 BM25 ranked search with prefix/partial token matching + substring fallback
- Lightweight Knowledge Graph via `memory_links` (depends_on, pairs_with, evolved_from, etc.)
- Smart deduplication/upsert preventing redundant entries in the same project
- Cross-project recall (`recall_project`), full CRUD, and JSON export/import
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple, Union

from memory.db_maintenance import (
    MIGRATIONS,
    SCHEMA_SQL,
    SCHEMA_USER_VERSION,
    _dedupe_strs as _dedupe_str_list,
    _norm_list as normalize_list,
    apply_import_records,
    backup_sqlite_db,
    build_export_payload,
    init_schema_and_migrate,
    insert_audit_run,
    query_audit_history,
    query_stats_payload,
    query_telemetry_payload,
    restore_sqlite_db,
    rotate_backups,
    validate_import_payload,
)
from memory.semantic_search import (
    CONCEPT_CLUSTERS,
    TR_CHAR_MAP,
    build_fts_or_query as _build_fts_or_query,
    build_fts_query as _build_fts_query,
    cosine_similarity as _cosine_similarity,
    normalize_text,
    redact_write_secrets as _redact_write_secrets,
    semantic_vector as _semantic_vector,
)
MAX_TITLE_LEN = 240
MAX_PROJECT_LEN = 120
MAX_SUMMARY_LEN = 2000
MAX_CONTENT_LEN = 120_000
MAX_CODE_LEN = 120_000
MAX_TAGS_COUNT = 32
MAX_SOURCE_FILES_COUNT = 64
FALLBACK_SCAN_CAP = 500  # DATA-04: Bounded fallback candidate scan for large DBs
DEDUP_CANDIDATE_CAP = 200  # DATA-02: Bounded candidate cap for duplicate similarity checks

VALID_CATEGORIES = (
    "frontend_pattern",
    "backend_module",
    "architecture",
    "design_system",
    "preference",
    "snippet",
    "bugfix",
    "workflow",
)

VALID_RELATIONS = (
    "depends_on",
    "pairs_with",
    "evolved_from",
    "replaces",
    "related_to",
)

def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def resolve_db_path(db_path: Optional[Union[str, Path]] = None) -> Path:
    if db_path is not None:
        return Path(db_path).expanduser().resolve()
    env_val = os.environ.get("BRAIN_DB_PATH", "").strip()
    if env_val:
        return Path(env_val).expanduser().resolve()
    return (Path.home() / ".agent-brain" / "brain.db").resolve()


class BrainStore:
    """Persistent SQLite + FTS5 + Link Graph storage for cross-project agent memory."""

    def __init__(self, db_path: Optional[Union[str, Path]] = None) -> None:
        self.db_path = resolve_db_path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            init_schema_and_migrate(conn)

    def schema_version(self) -> int:
        with self._connect() as conn:
            return int(conn.execute("PRAGMA user_version").fetchone()[0])

    def backup_db(self, dest_path: Union[str, Path]) -> Dict[str, Any]:
        return backup_sqlite_db(self.db_path, dest_path)

    def _sync_fts(self, conn: sqlite3.Connection, row: Dict[str, Any]) -> None:
        mid = row["id"]
        conn.execute("DELETE FROM memories_fts WHERE memory_id = ?", (mid,))
        tags_text = " ".join(row["tags"]) if isinstance(row["tags"], list) else str(row["tags"])
        conn.execute(
            """
            INSERT INTO memories_fts (
                memory_id, project_norm, title_norm, category_norm,
                tags_norm, summary_norm, content_norm, code_norm
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mid,
                normalize_text(row["project_name"]),
                normalize_text(row["title"]),
                normalize_text(row["category"]),
                normalize_text(tags_text),
                normalize_text(row["summary"]),
                normalize_text(row["content"]),
                normalize_text(row["code_snippet"]),
            ),
        )

    def _row_to_dict(self, row: sqlite3.Row, include_content: bool = True) -> Dict[str, Any]:
        tags = normalize_list(row["tags"])
        source_files = normalize_list(row["source_files"])
        item: Dict[str, Any] = {
            "id": int(row["id"]),
            "project_name": row["project_name"],
            "title": row["title"],
            "category": row["category"],
            "tags": tags,
            "summary": row["summary"],
            "source_files": source_files,
            "usage_count": int(row["usage_count"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        if include_content:
            item["content"] = row["content"]
            item["code_snippet"] = row["code_snippet"]
        return item

    def _validate_category(self, category: str) -> str:
        cat = category.strip().lower()
        if cat not in VALID_CATEGORIES:
            raise ValueError(
                f"Invalid category '{category}'. Must be one of: {', '.join(VALID_CATEGORIES)}"
            )
        return cat

    def _find_duplicate(
        self,
        conn: sqlite3.Connection,
        norm_project: str,
        norm_title: str,
        category: str,
        summary: str,
    ) -> Optional[sqlite3.Row]:
        # 1. Exact normalized (project, title) match
        exact = conn.execute(
            "SELECT * FROM memories WHERE normalized_project = ? AND normalized_title = ? LIMIT 1",
            (norm_project, norm_title),
        ).fetchone()
        if exact is not None:
            return exact

        # 2. High similarity match within same project & category (bounded by DEDUP_CANDIDATE_CAP)
        candidates = conn.execute(
            "SELECT * FROM memories WHERE normalized_project = ? AND category = ? "
            "ORDER BY updated_at DESC LIMIT ?",
            (norm_project, category, DEDUP_CANDIDATE_CAP),
        ).fetchall()
        probe = f"{norm_title} {normalize_text(summary)}".strip()
        if not probe:
            return None
        for cand in candidates:
            existing_probe = f"{cand['normalized_title']} {normalize_text(cand['summary'])}".strip()
            ratio = SequenceMatcher(None, probe, existing_probe).ratio()
            if ratio >= 0.88:
                return cand
        return None

    def save_memory(
        self,
        *,
        project_name: str,
        title: str,
        category: str,
        summary: str = "",
        content: str = "",
        code_snippet: str = "",
        tags: Optional[Union[str, Sequence[str]]] = None,
        source_files: Optional[Union[str, Sequence[str]]] = None,
        deduplicate: bool = True,
        redact_secrets: bool = True,
    ) -> Dict[str, Any]:
        project_clean = project_name.strip()
        title_clean = title.strip()
        if not project_clean or not title_clean:
            raise ValueError("Both 'project_name' and 'title' are required.")
        # DATA-08: Consistent input bounds across CLI, REST, and MCP
        if len(project_clean) > MAX_PROJECT_LEN:
            raise ValueError(f"'project_name' exceeds maximum length ({MAX_PROJECT_LEN}).")
        if len(title_clean) > MAX_TITLE_LEN:
            raise ValueError(f"'title' exceeds maximum length ({MAX_TITLE_LEN}).")
        if len(summary) > MAX_SUMMARY_LEN:
            raise ValueError(f"'summary' exceeds maximum length ({MAX_SUMMARY_LEN}).")
        if len(content) > MAX_CONTENT_LEN:
            raise ValueError(f"'content' exceeds maximum length ({MAX_CONTENT_LEN}).")
        if len(code_snippet) > MAX_CODE_LEN:
            raise ValueError(f"'code_snippet' exceeds maximum length ({MAX_CODE_LEN}).")

        if redact_secrets:
            summary = _redact_write_secrets(summary)
            content = _redact_write_secrets(content)
            code_snippet = _redact_write_secrets(code_snippet)

        cat = self._validate_category(category)
        tag_list = normalize_list(tags)[:MAX_TAGS_COUNT]
        file_list = normalize_list(source_files)[:MAX_SOURCE_FILES_COUNT]
        norm_proj = normalize_text(project_clean)
        norm_title = normalize_text(title_clean)
        now = utc_now_iso()

        with self._connect() as conn:
            if deduplicate:
                dup = self._find_duplicate(conn, norm_proj, norm_title, cat, summary)
                if dup is not None:
                    merged_tags = _dedupe_str_list(normalize_list(dup["tags"]) + tag_list)
                    merged_files = _dedupe_str_list(normalize_list(dup["source_files"]) + file_list)
                    new_summary = summary.strip() or dup["summary"]
                    new_content = content.strip() or dup["content"]
                    new_code = code_snippet if code_snippet.strip() else dup["code_snippet"]
                    conn.execute(
                        """
                        UPDATE memories
                        SET title = ?, category = ?, tags = ?, summary = ?, content = ?,
                            code_snippet = ?, source_files = ?, updated_at = ?,
                            normalized_title = ?
                        WHERE id = ?
                        """,
                        (
                            title_clean,
                            cat,
                            json.dumps(merged_tags, ensure_ascii=False),
                            new_summary,
                            new_content,
                            new_code,
                            json.dumps(merged_files, ensure_ascii=False),
                            now,
                            norm_title,
                            dup["id"],
                        ),
                    )
                    updated_row = conn.execute(
                        "SELECT * FROM memories WHERE id = ?", (dup["id"],)
                    ).fetchone()
                    item = self._row_to_dict(updated_row)
                    self._sync_fts(conn, item)
                    return {"action": "updated", "deduplicated": True, "memory": item}

            cur = conn.execute(
                """
                INSERT INTO memories (
                    project_name, title, category, tags, summary, content,
                    code_snippet, source_files, usage_count, created_at, updated_at,
                    normalized_project, normalized_title
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?)
                """,
                (
                    project_clean,
                    title_clean,
                    cat,
                    json.dumps(tag_list, ensure_ascii=False),
                    summary.strip(),
                    content.strip(),
                    code_snippet,
                    json.dumps(file_list, ensure_ascii=False),
                    now,
                    now,
                    norm_proj,
                    norm_title,
                ),
            )
            new_id = int(cur.lastrowid)
            created_row = conn.execute("SELECT * FROM memories WHERE id = ?", (new_id,)).fetchone()
            item = self._row_to_dict(created_row)
            self._sync_fts(conn, item)
            return {"action": "created", "deduplicated": False, "memory": item}

    def get_memory(self, memory_id: int, increment_usage: bool = True) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
            if row is None:
                return None
            if increment_usage:
                conn.execute(
                    "UPDATE memories SET usage_count = usage_count + 1 WHERE id = ?",
                    (memory_id,),
                )
                row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
            item = self._row_to_dict(row, include_content=True)
            item["links"] = self._get_links_for_id(conn, memory_id)
            return item

    def _get_links_for_id(self, conn: sqlite3.Connection, memory_id: int) -> List[Dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT l.id, l.source_id, l.target_id, l.relation, l.note, l.created_at,
                   s.title AS source_title, s.project_name AS source_project,
                   t.title AS target_title, t.project_name AS target_project
            FROM memory_links l
            JOIN memories s ON s.id = l.source_id
            JOIN memories t ON t.id = l.target_id
            WHERE l.source_id = ? OR l.target_id = ?
            ORDER BY l.id ASC
            """,
            (memory_id, memory_id),
        ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "direction": "outgoing" if int(r["source_id"]) == memory_id else "incoming",
                "source_id": int(r["source_id"]),
                "target_id": int(r["target_id"]),
                "relation": r["relation"],
                "note": r["note"],
                "peer_id": int(r["target_id"]) if int(r["source_id"]) == memory_id else int(r["source_id"]),
                "peer_title": r["target_title"] if int(r["source_id"]) == memory_id else r["source_title"],
                "peer_project": r["target_project"] if int(r["source_id"]) == memory_id else r["source_project"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def link_memories(
        self,
        source_id: int,
        target_id: int,
        relation: str = "related_to",
        note: str = "",
    ) -> Dict[str, Any]:
        if source_id == target_id:
            raise ValueError("Cannot link a memory entry to itself.")
        rel = relation.strip().lower()
        if rel not in VALID_RELATIONS:
            raise ValueError(
                f"Invalid relation '{relation}'. Must be one of: {', '.join(VALID_RELATIONS)}"
            )
        now = utc_now_iso()
        with self._connect() as conn:
            for mid in (source_id, target_id):
                if conn.execute("SELECT 1 FROM memories WHERE id = ?", (mid,)).fetchone() is None:
                    raise ValueError(f"Memory id {mid} does not exist.")
            conn.execute(
                """
                INSERT INTO memory_links (source_id, target_id, relation, note, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(source_id, target_id, relation)
                DO UPDATE SET note = excluded.note
                """,
                (source_id, target_id, rel, note.strip(), now),
            )
            row = conn.execute(
                """
                SELECT * FROM memory_links
                WHERE source_id = ? AND target_id = ? AND relation = ?
                """,
                (source_id, target_id, rel),
            ).fetchone()
            return {
                "id": int(row["id"]),
                "source_id": int(row["source_id"]),
                "target_id": int(row["target_id"]),
                "relation": row["relation"],
                "note": row["note"],
                "created_at": row["created_at"],
            }

    def update_memory(
        self,
        memory_id: int,
        *,
        project_name: Optional[str] = None,
        title: Optional[str] = None,
        category: Optional[str] = None,
        summary: Optional[str] = None,
        content: Optional[str] = None,
        code_snippet: Optional[str] = None,
        tags: Optional[Union[str, Sequence[str]]] = None,
        source_files: Optional[Union[str, Sequence[str]]] = None,
    ) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            existing = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
            if existing is None:
                return None

            new_proj = project_name.strip() if project_name is not None else existing["project_name"]
            new_title = title.strip() if title is not None else existing["title"]
            new_cat = self._validate_category(category) if category is not None else existing["category"]
            new_summary = summary.strip() if summary is not None else existing["summary"]
            new_content = content.strip() if content is not None else existing["content"]
            new_code = code_snippet if code_snippet is not None else existing["code_snippet"]
            new_tags = (
                json.dumps(normalize_list(tags), ensure_ascii=False)
                if tags is not None
                else existing["tags"]
            )
            new_files = (
                json.dumps(normalize_list(source_files), ensure_ascii=False)
                if source_files is not None
                else existing["source_files"]
            )
            now = utc_now_iso()

            conn.execute(
                """
                UPDATE memories
                SET project_name = ?, title = ?, category = ?, tags = ?, summary = ?,
                    content = ?, code_snippet = ?, source_files = ?, updated_at = ?,
                    normalized_project = ?, normalized_title = ?
                WHERE id = ?
                """,
                (
                    new_proj,
                    new_title,
                    new_cat,
                    new_tags,
                    new_summary,
                    new_content,
                    new_code,
                    new_files,
                    now,
                    normalize_text(new_proj),
                    normalize_text(new_title),
                    memory_id,
                ),
            )
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
            item = self._row_to_dict(row, include_content=True)
            self._sync_fts(conn, item)
            item["links"] = self._get_links_for_id(conn, memory_id)
            return item

    def delete_memory(self, memory_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            conn.execute("DELETE FROM memories_fts WHERE memory_id = ?", (memory_id,))
            return cur.rowcount > 0

    def list_memories(
        self,
        *,
        project_name: Optional[str] = None,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        proj_param = f"%{normalize_text(project_name)}%" if project_name else None
        cat_param = self._validate_category(category) if category else None
        sql = (
            "SELECT * FROM memories "
            "WHERE (? IS NULL OR normalized_project LIKE ?) "
            "AND (? IS NULL OR category = ?) "
            "ORDER BY updated_at DESC, id DESC LIMIT ? OFFSET ?"
        )
        params: List[Any] = [
            proj_param,
            proj_param,
            cat_param,
            cat_param,
            max(1, int(limit)),
            max(0, int(offset)),
        ]

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            items = [self._row_to_dict(r, include_content=False) for r in rows]

        if tag:
            norm_tag = normalize_text(tag)
            items = [
                it for it in items if any(norm_tag in normalize_text(t) for t in it["tags"])
            ]
        return items

    @staticmethod
    def _matches_tags(item_tags: Sequence[str], tag_filters: Sequence[str]) -> bool:
        if not tag_filters:
            return True
        norm_tags = [normalize_text(t) for t in item_tags]
        return all(any(tf in nt for nt in norm_tags) for tf in tag_filters)

    def _list_filtered_memories(
        self,
        *,
        project_name: Optional[str],
        cat_filter: Optional[str],
        tag_filters: List[str],
        limit: int,
        include_content: bool,
    ) -> List[Dict[str, Any]]:
        results = self.list_memories(project_name=project_name, category=cat_filter, limit=limit * 3)
        if include_content and results:
            with self._connect() as conn:
                full_items = []
                for r in results:
                    row = conn.execute("SELECT * FROM memories WHERE id = ?", (r["id"],)).fetchone()
                    if row:
                        full_items.append(self._row_to_dict(row, include_content=True))
                results = full_items
        if tag_filters:
            results = [it for it in results if self._matches_tags(it["tags"], tag_filters)]
        return results[:limit]

    def _search_fts_hits(
        self,
        conn: sqlite3.Connection,
        query: str,
        *,
        norm_proj: Optional[str],
        cat_filter: Optional[str],
        limit: int,
    ) -> Tuple[List[Tuple[float, sqlite3.Row]], set]:
        hits: List[Tuple[float, sqlite3.Row]] = []
        seen_ids: set = set()
        for fts_expr, penalty in ((_build_fts_query(query), 0.0), (_build_fts_or_query(query), 5.0)):
            if not fts_expr:
                continue
            clauses = ["memories_fts MATCH ?"]
            params: List[Any] = [fts_expr]
            if norm_proj:
                clauses.append("m.normalized_project LIKE ?")
                params.append(f"%{norm_proj}%")
            if cat_filter:
                clauses.append("m.category = ?")
                params.append(cat_filter)
            sql = (
                "SELECT m.*, bm25(memories_fts, 2.0, 4.0, 1.5, 3.0, 2.5, 1.0, 0.8) AS rank_score "
                "FROM memories_fts JOIN memories m ON m.id = memories_fts.memory_id "
                f"WHERE {' AND '.join(clauses)} "
                "ORDER BY rank_score ASC, m.usage_count DESC, m.updated_at DESC LIMIT ?"
            )
            params.append(limit * 3)
            try:
                rows = conn.execute(sql, params).fetchall()
            except sqlite3.OperationalError:
                rows = []
            for row in rows:
                mid = int(row["id"])
                if mid not in seen_ids:
                    seen_ids.add(mid)
                    hits.append((float(row["rank_score"]) + penalty, row))
            if len(hits) >= limit:
                break
        return hits, seen_ids

    def _search_fallback_hits(
        self,
        conn: sqlite3.Connection,
        norm_q: str,
        *,
        norm_proj: Optional[str],
        cat_filter: Optional[str],
        hits: List[Tuple[float, sqlite3.Row]],
        seen_ids: set,
    ) -> None:
        proj_like = f"%{norm_proj}%" if norm_proj else None
        candidates = conn.execute(
            "SELECT * FROM memories WHERE (? IS NULL OR normalized_project LIKE ?) "
            "AND (? IS NULL OR category = ?) ORDER BY usage_count DESC, updated_at DESC LIMIT ?",
            [proj_like, proj_like, cat_filter, cat_filter, FALLBACK_SCAN_CAP],
        ).fetchall()
        q_tokens = norm_q.split()
        haystacks: List[Tuple[int, sqlite3.Row, str]] = []
        for row in candidates:
            mid = int(row["id"])
            if mid in seen_ids:
                continue
            hay = normalize_text(
                f"{row['project_name']} {row['title']} {row['tags']} {row['summary']} {row['content']} {row['code_snippet']}"
            )
            haystacks.append((mid, row, hay))
            if all(tok in hay for tok in q_tokens):
                seen_ids.add(mid)
                hits.append((10.0, row))

        if hits:
            return
        q_vec = _semantic_vector(norm_q)
        for mid, row, hay in haystacks:
            sim = _cosine_similarity(q_vec, _semantic_vector(hay))
            if sim >= 0.14:
                seen_ids.add(mid)
                hits.append((20.0 - min(sim, 1.0) * 8.0, row))

    def search_memory(
        self,
        query: str = "",
        *,
        project_name: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[Union[str, Sequence[str]]] = None,
        limit: int = 10,
        include_content: bool = False,
    ) -> List[Dict[str, Any]]:
        tag_filters = [normalize_text(t) for t in normalize_list(tags)]
        norm_proj = normalize_text(project_name) if project_name else None
        cat_filter = self._validate_category(category) if category else None
        limit = max(1, int(limit))

        if not query or not query.strip():
            return self._list_filtered_memories(
                project_name=project_name,
                cat_filter=cat_filter,
                tag_filters=tag_filters,
                limit=limit,
                include_content=include_content,
            )

        norm_q = normalize_text(query)
        with self._connect() as conn:
            hits, seen_ids = self._search_fts_hits(
                conn, query, norm_proj=norm_proj, cat_filter=cat_filter, limit=limit
            )
            if len(hits) < limit and norm_q:
                self._search_fallback_hits(
                    conn, norm_q, norm_proj=norm_proj, cat_filter=cat_filter, hits=hits, seen_ids=seen_ids
                )
            hits.sort(key=lambda pair: pair[0])
            out: List[Dict[str, Any]] = []
            for score, row in hits:
                item = self._row_to_dict(row, include_content=include_content)
                if not self._matches_tags(item["tags"], tag_filters):
                    continue
                item["relevance_score"] = round(-score, 4)
                item["match_type"] = "semantic" if score >= 12.0 else "fts"
                out.append(item)
                if len(out) >= limit:
                    break
            return out

    def recall_project(
        self,
        project_name: str,
        *,
        query: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """Cross-project recall: fetch all relevant patterns/modules/links from a named project."""
        if query and query.strip():
            items = self.search_memory(
                query,
                project_name=project_name,
                category=category,
                limit=limit,
                include_content=True,
            )
        else:
            summary_items = self.list_memories(
                project_name=project_name,
                category=category,
                limit=limit,
            )
            items = []
            with self._connect() as conn:
                for it in summary_items:
                    row = conn.execute("SELECT * FROM memories WHERE id = ?", (it["id"],)).fetchone()
                    if row:
                        full = self._row_to_dict(row, include_content=True)
                        full["links"] = self._get_links_for_id(conn, it["id"])
                        items.append(full)
        with self._connect() as conn:
            for it in items:
                if "links" not in it:
                    it["links"] = self._get_links_for_id(conn, it["id"])
        return {
            "project_query": project_name,
            "count": len(items),
            "memories": items,
        }

    def stats(self) -> Dict[str, Any]:
        with self._connect() as conn:
            return query_stats_payload(conn, self.db_path)

    def record_audit_run(
        self,
        *,
        project_name: str,
        target_path: str,
        mode: str,
        score: int,
        summary: Dict[str, Any],
        auditors_run: Sequence[str],
    ) -> Dict[str, Any]:
        with self._connect() as conn:
            return insert_audit_run(
                conn,
                project_name=project_name,
                target_path=target_path,
                mode=mode,
                score=score,
                summary=summary,
                auditors_run=auditors_run,
            )

    def get_audit_history(
        self,
        *,
        project_name: Optional[str] = None,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            return query_audit_history(conn, project_name=project_name, limit=limit)

    def get_telemetry(self) -> Dict[str, Any]:
        """Return purely local quality & memory telemetry aggregated from brain.db."""
        with self._connect() as conn:
            return query_telemetry_payload(conn)

    def export_json(self, output_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
        with self._connect() as conn:
            return build_export_payload(self, conn, output_path=output_path)

    def import_json(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, int]:
        """Validate entire JSON payload upfront and apply atomically (DATA-03)."""
        validated_mems, links_in = validate_import_payload(
            source,
            validate_category_fn=self._validate_category,
            valid_relations=VALID_RELATIONS,
            max_tags=MAX_TAGS_COUNT,
            max_files=MAX_SOURCE_FILES_COUNT,
        )
        with self._connect() as conn:
            return apply_import_records(self, conn, validated_mems, links_in)

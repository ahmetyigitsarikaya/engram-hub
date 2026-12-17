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
import math
import os
import re
import sqlite3
import unicodedata
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple, Union

# Bilingual (TR/EN) conceptual synonym clusters for zero-cloud hybrid semantic search
CONCEPT_CLUSTERS: Tuple[Tuple[str, ...], ...] = (
    ("oturum", "session", "auth", "authentication", "login", "cookie", "httponly", "csrf", "jwt", "rbac", "yetki", "giris", "kimlik"),
    ("guvenlik", "security", "ssrf", "hmac", "xss", "sqli", "injection", "sanitize", "secret", "sifre", "hash", "pbkdf2", "argon2", "firewall"),
    ("tasarim", "design", "token", "tokens", "theme", "tema", "dark", "light", "koyu", "acik", "css", "tailwind", "arayuz", "ui", "tipografi", "contrast"),
    ("veritabani", "database", "sql", "sqlite", "postgres", "postgresql", "migration", "migrasyon", "schema", "sema", "index", "indeks", "fts5", "wal"),
    ("performans", "performance", "latency", "gecikme", "cache", "onbellek", "bundle", "memory", "bellek", "hiz", "optimizasyon", "n+1", "p95"),
    ("canli", "realtime", "sse", "websocket", "stream", "akis", "event", "olay", "webhook", "replay", "bildirim", "alert"),
    ("test", "testing", "pytest", "vitest", "unittest", "mock", "fixture", "regression", "regresyon", "coverage", "dogrulama"),
    ("altyapi", "infra", "docker", "dockerfile", "compose", "nginx", "caddy", "systemd", "deploy", "dagitim", "ci", "sunucu", "linux"),
    ("izleme", "observability", "logging", "log", "metrics", "metrik", "prometheus", "slo", "sla", "health", "readiness", "trace", "runbook", "incident"),
    ("ceviri", "i18n", "localization", "dil", "locale", "turkce", "ingilizce", "plural", "rtl", "erisilebilirlik", "a11y", "wcag", "klavye", "aria"),
)

_TOKEN_TO_CONCEPTS: Dict[str, List[str]] = {}
for _idx, _cluster in enumerate(CONCEPT_CLUSTERS):
    _cid = f"__concept_{_idx}__"
    for _word in _cluster:
        _TOKEN_TO_CONCEPTS.setdefault(_word, []).append(_cid)


def _semantic_vector(norm_text: str) -> Counter:
    """Build a lightweight zero-cloud hybrid vector (words + concept clusters + char 3-grams)."""
    vec: Counter = Counter()
    words = [w for w in norm_text.split() if len(w) >= 2]
    for w in words:
        vec[f"w:{w}"] += 1.0
        for cid in _TOKEN_TO_CONCEPTS.get(w, ()):
            vec[cid] += 2.2
        if len(w) >= 5:
            stem = w[:5]
            for kw, cids in _TOKEN_TO_CONCEPTS.items():
                if kw.startswith(stem) or (len(kw) >= 5 and w.startswith(kw[:5])):
                    for cid in cids:
                        vec[cid] += 1.6
        if len(w) >= 4:
            for i in range(len(w) - 2):
                vec[f"g:{w[i:i+3]}"] += 0.35
    return vec


def _cosine_similarity(v1: Counter, v2: Counter) -> float:
    if not v1 or not v2:
        return 0.0
    if len(v1) > len(v2):
        v1, v2 = v2, v1
    dot = sum(val * v2[k] for k, val in v1.items() if k in v2)
    if dot <= 0.0:
        return 0.0
    n1 = math.sqrt(sum(v * v for v in v1.values()))
    n2 = math.sqrt(sum(v * v for v in v2.values()))
    if n1 == 0.0 or n2 == 0.0:
        return 0.0
    return dot / (n1 * n2)


SCHEMA_USER_VERSION = 2
MAX_TITLE_LEN = 240
MAX_PROJECT_LEN = 120
MAX_SUMMARY_LEN = 2000
MAX_CONTENT_LEN = 120_000
MAX_CODE_LEN = 120_000
MAX_TAGS_COUNT = 32
MAX_SOURCE_FILES_COUNT = 64

_WRITE_SECRET_PATTERNS: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"), "<REDACTED_PRIVATE_KEY>"),
    (re.compile(r"\b(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})\b"), "<REDACTED_SECRET>"),
)


def _redact_write_secrets(text: str) -> str:
    if not text:
        return text
    cleaned = text
    for pat, repl in _WRITE_SECRET_PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    return cleaned


def backup_sqlite_db(src_path: Union[str, Path], dst_path: Union[str, Path]) -> Dict[str, Any]:
    """
    WAL-safe online SQLite backup using sqlite3.Connection.backup() followed by
    PRAGMA integrity_check on the destination file (DATA-01).
    """
    src = Path(src_path).expanduser().resolve()
    dst = Path(dst_path).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Source SQLite DB not found: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_dst = dst.with_suffix(dst.suffix + ".tmp")
    if tmp_dst.exists():
        tmp_dst.unlink()

    src_conn = sqlite3.connect(str(src), timeout=15.0)
    dst_conn = sqlite3.connect(str(tmp_dst), timeout=15.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
        check = dst_conn.execute("PRAGMA integrity_check").fetchone()
        integrity = str(check[0]) if check else "unknown"
        if integrity.lower() != "ok":
            raise RuntimeError(f"SQLite backup failed integrity_check: {integrity}")
    finally:
        dst_conn.close()
        src_conn.close()

    os.replace(tmp_dst, dst)
    return {"ok": True, "backup_path": str(dst), "integrity": "ok"}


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

TR_CHAR_MAP = str.maketrans(
    {
        "ç": "c",
        "Ç": "c",
        "ğ": "g",
        "Ğ": "g",
        "ı": "i",
        "I": "i",
        "İ": "i",
        "ö": "o",
        "Ö": "o",
        "ş": "s",
        "Ş": "s",
        "ü": "u",
        "Ü": "u",
    }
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


def normalize_text(text: Optional[str]) -> str:
    """Normalize Turkish and English characters into ASCII lowercase searchable text."""
    if not text:
        return ""
    mapped = text.translate(TR_CHAR_MAP)
    decomposed = unicodedata.normalize("NFKD", mapped)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    lowered = ascii_only.lower()
    cleaned = re.sub(r"[^a-z0-9_/\-.]+", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_list(value: Optional[Union[str, Sequence[str]]]) -> List[str]:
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
                    return _dedupe_str_list([str(x).strip() for x in parsed if str(x).strip()])
            except json.JSONDecodeError:
                pass
        parts = [p.strip() for p in re.split(r"[,;\n]+", raw) if p.strip()]
        return _dedupe_str_list(parts)
    return _dedupe_str_list([str(x).strip() for x in value if str(x).strip()])


def _dedupe_str_list(items: Iterable[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _build_fts_query(query: str) -> str:
    tokens = [t for t in re.split(r"[^a-z0-9]+", normalize_text(query)) if t]
    if not tokens:
        return ""
    # Prefix match every token so partial words match seamlessly
    return " AND ".join(f'"{tok}"*' for tok in tokens)


def _build_fts_or_query(query: str) -> str:
    tokens = [t for t in re.split(r"[^a-z0-9]+", normalize_text(query)) if t]
    if not tokens:
        return ""
    return " OR ".join(f'"{tok}"*' for tok in tokens)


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
            conn.executescript(
                """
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
            )
            # DATA-02: Track schema version via PRAGMA user_version
            cur_ver = int(conn.execute("PRAGMA user_version").fetchone()[0])
            if cur_ver < SCHEMA_USER_VERSION:
                conn.execute(f"PRAGMA user_version = {SCHEMA_USER_VERSION}")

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

        # 2. High similarity match within same project & category
        candidates = conn.execute(
            "SELECT * FROM memories WHERE normalized_project = ? AND category = ?",
            (norm_project, category),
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
            results = self.list_memories(
                project_name=project_name,
                category=cat_filter,
                limit=limit * 3,
            )
            if include_content:
                with self._connect() as conn:
                    full_items = []
                    for r in results:
                        row = conn.execute("SELECT * FROM memories WHERE id = ?", (r["id"],)).fetchone()
                        if row:
                            full_items.append(self._row_to_dict(row, include_content=True))
                    results = full_items
            if tag_filters:
                results = [
                    it
                    for it in results
                    if all(
                        any(tf in normalize_text(t) for t in it["tags"])
                        for tf in tag_filters
                    )
                ]
            return results[:limit]

        fts_and = _build_fts_query(query)
        fts_or = _build_fts_or_query(query)
        norm_q = normalize_text(query)

        with self._connect() as conn:
            hits: List[Tuple[float, sqlite3.Row]] = []
            seen_ids = set()

            for fts_expr, penalty in ((fts_and, 0.0), (fts_or, 5.0)):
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

                sql = f"""
                    SELECT m.*, bm25(memories_fts, 2.0, 4.0, 1.5, 3.0, 2.5, 1.0, 0.8) AS rank_score
                    FROM memories_fts
                    JOIN memories m ON m.id = memories_fts.memory_id
                    WHERE {' AND '.join(clauses)}
                    ORDER BY rank_score ASC, m.usage_count DESC, m.updated_at DESC
                    LIMIT ?
                """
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

            # Substring + zero-cloud semantic fallback (TR/EN concepts + char n-gram cosine)
            q_vec = _semantic_vector(norm_q) if norm_q else Counter()
            if len(hits) < limit and norm_q:
                proj_like = f"%{norm_proj}%" if norm_proj else None
                fallback_sql = (
                    "SELECT * FROM memories "
                    "WHERE (? IS NULL OR normalized_project LIKE ?) "
                    "AND (? IS NULL OR category = ?)"
                )
                fallback_params = [proj_like, proj_like, cat_filter, cat_filter]
                for row in conn.execute(fallback_sql, fallback_params).fetchall():
                    mid = int(row["id"])
                    if mid in seen_ids:
                        continue
                    haystack = normalize_text(
                        f"{row['project_name']} {row['title']} {row['tags']} {row['summary']} {row['content']} {row['code_snippet']}"
                    )
                    if all(tok in haystack for tok in norm_q.split()):
                        seen_ids.add(mid)
                        hits.append((10.0, row))

                # Zero-cloud semantic fallback when direct FTS/substring found no matches
                if not hits:
                    for row in conn.execute(fallback_sql, fallback_params).fetchall():
                        mid = int(row["id"])
                        if mid in seen_ids:
                            continue
                        haystack = normalize_text(
                            f"{row['project_name']} {row['title']} {row['tags']} {row['summary']} {row['content']} {row['code_snippet']}"
                        )
                        sim = _cosine_similarity(q_vec, _semantic_vector(haystack))
                        if sim >= 0.14:
                            seen_ids.add(mid)
                            hits.append((20.0 - min(sim, 1.0) * 8.0, row))

            hits.sort(key=lambda pair: pair[0])
            out: List[Dict[str, Any]] = []
            for score, row in hits:
                item = self._row_to_dict(row, include_content=include_content)
                if tag_filters and not all(
                    any(tf in normalize_text(t) for t in item["tags"]) for tf in tag_filters
                ):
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
            total = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
            links = conn.execute("SELECT COUNT(*) FROM memory_links").fetchone()[0]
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
            audit_count = conn.execute("SELECT COUNT(*) FROM audit_runs").fetchone()[0]
        return {
            "db_path": str(self.db_path),
            "total_memories": int(total),
            "total_links": int(links),
            "total_audit_runs": int(audit_count),
            "by_category": by_cat,
            "by_project": by_proj,
        }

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
        now = utc_now_iso()
        with self._connect() as conn:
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
            rid = int(cur.lastrowid)
        return {
            "id": rid,
            "project_name": project_name,
            "target_path": str(target_path),
            "mode": mode,
            "score": int(score),
            "summary": summary,
            "auditors_run": list(auditors_run),
            "created_at": now,
        }

    def get_audit_history(
        self,
        *,
        project_name: Optional[str] = None,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        proj_like = f"%{project_name.strip().lower()}%" if project_name else None
        sql = (
            "SELECT * FROM audit_runs "
            "WHERE (? IS NULL OR LOWER(project_name) LIKE ?) "
            "ORDER BY id DESC LIMIT ?"
        )
        params: List[Any] = [proj_like, proj_like, max(1, int(limit))]
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        out: List[Dict[str, Any]] = []
        for r in rows:
            out.append({
                "id": int(r["id"]),
                "project_name": r["project_name"],
                "target_path": r["target_path"],
                "mode": r["mode"],
                "score": int(r["score"]),
                "summary": json.loads(r["summary_json"] or "{}"),
                "auditors_run": json.loads(r["auditors_json"] or "[]"),
                "created_at": r["created_at"],
            })
        return out

    def get_telemetry(self) -> Dict[str, Any]:
        """Return purely local quality & memory telemetry aggregated from brain.db."""
        with self._connect() as conn:
            total_mem = int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
            total_links = int(conn.execute("SELECT COUNT(*) FROM memory_links").fetchone()[0])
            total_audits = int(conn.execute("SELECT COUNT(*) FROM audit_runs").fetchone()[0])
            cat_rows = conn.execute(
                "SELECT category, COUNT(*) AS c FROM memories GROUP BY category ORDER BY c DESC"
            ).fetchall()
            top_mem_rows = conn.execute(
                "SELECT id, project_name, title, category, usage_count, updated_at "
                "FROM memories ORDER BY usage_count DESC, updated_at DESC LIMIT 8"
            ).fetchall()
            bp_count = int(
                conn.execute("SELECT COUNT(*) FROM memories WHERE LOWER(tags) LIKE '%\"blueprint\"%'").fetchone()[0]
            )
            audit_rows = conn.execute(
                "SELECT project_name, mode, score, summary_json, created_at "
                "FROM audit_runs ORDER BY id DESC LIMIT 20"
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

        avg_score = (
            round(sum(x["score"] for x in recent_scores) / len(recent_scores), 1)
            if recent_scores
            else None
        )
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

    def export_json(self, output_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
        with self._connect() as conn:
            memories = [
                self._row_to_dict(r, include_content=True)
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
            "exported_at": utc_now_iso(),
            "memories": memories,
            "links": links,
        }
        if output_path is not None:
            p = Path(output_path).expanduser().resolve()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return payload

    def import_json(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, int]:
        """Validate entire JSON payload upfront and apply atomically (DATA-03)."""
        if isinstance(source, dict):
            payload = source
        else:
            payload = json.loads(Path(source).expanduser().resolve().read_text(encoding="utf-8"))

        if not isinstance(payload, dict):
            raise ValueError("Import payload must be a JSON object.")
        sv = payload.get("schema_version", 1)
        if sv not in (1, 2):
            raise ValueError(f"Unsupported import schema_version: {sv}")

        memories_in = payload.get("memories", [])
        links_in = payload.get("links", [])
        if not isinstance(memories_in, list) or not isinstance(links_in, list):
            raise ValueError("'memories' and 'links' must be lists.")

        # Pre-validate ALL records before mutating live database (all-or-nothing)
        validated_mems: List[Dict[str, Any]] = []
        for idx, m in enumerate(memories_in):
            if not isinstance(m, dict):
                raise ValueError(f"Memory entry #{idx} must be an object.")
            proj = str(m.get("project_name") or "").strip()
            ttl = str(m.get("title") or "").strip()
            if not proj or not ttl:
                raise ValueError(f"Memory entry #{idx} missing required 'project_name' or 'title'.")
            cat = self._validate_category(str(m.get("category") or ""))
            validated_mems.append({
                "old_id": m.get("id"),
                "project_name": proj,
                "title": ttl,
                "category": cat,
                "summary": str(m.get("summary") or ""),
                "content": str(m.get("content") or ""),
                "code_snippet": str(m.get("code_snippet") or ""),
                "tags": normalize_list(m.get("tags", []))[:MAX_TAGS_COUNT],
                "source_files": normalize_list(m.get("source_files", []))[:MAX_SOURCE_FILES_COUNT],
            })

        for idx, lk in enumerate(links_in):
            if not isinstance(lk, dict) or "source_id" not in lk or "target_id" not in lk:
                raise ValueError(f"Link entry #{idx} missing 'source_id' or 'target_id'.")
            rel = str(lk.get("relation", "related_to")).strip().lower()
            if rel not in VALID_RELATIONS:
                raise ValueError(f"Link entry #{idx} has invalid relation '{rel}'.")

        id_map: Dict[int, int] = {}
        created = 0
        updated = 0
        links_imported = 0
        now = utc_now_iso()

        with self._connect() as conn:
            for m in validated_mems:
                norm_proj = normalize_text(m["project_name"])
                norm_title = normalize_text(m["title"])
                summary = _redact_write_secrets(m["summary"])
                content = _redact_write_secrets(m["content"])
                code_snip = _redact_write_secrets(m["code_snippet"])
                dup = self._find_duplicate(conn, norm_proj, norm_title, m["category"], summary)
                if dup is not None:
                    merged_tags = _dedupe_str_list(normalize_list(dup["tags"]) + m["tags"])
                    merged_files = _dedupe_str_list(normalize_list(dup["source_files"]) + m["source_files"])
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
                    row = conn.execute("SELECT * FROM memories WHERE id = ?", (dup["id"],)).fetchone()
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
                    row = conn.execute("SELECT * FROM memories WHERE id = ?", (new_id,)).fetchone()
                    created += 1
                self._sync_fts(conn, self._row_to_dict(row, include_content=True))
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

        return {
            "created": created,
            "updated": updated,
            "links_imported": links_imported,
        }

#!/usr/bin/env python3
"""
Text Normalization, Zero-Cloud Hybrid Semantic Scoring & WAL-Safe SQLite Backup
Helpers for `agent-brain` (`memory/semantic_search.py`).
"""

from __future__ import annotations

import math
import os
import re
import sqlite3
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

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

_WRITE_SECRET_PATTERNS: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"), "<REDACTED_PRIVATE_KEY>"),
    (re.compile(r"\b(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})\b"), "<REDACTED_SECRET>"),
)


def redact_write_secrets(text: str) -> str:
    if not text:
        return text
    cleaned = text
    for pat, repl in _WRITE_SECRET_PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    return cleaned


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


def build_fts_query(query: str) -> str:
    tokens = [t for t in re.split(r"[^a-z0-9]+", normalize_text(query)) if t]
    if not tokens:
        return ""
    return " AND ".join(f'"{tok}"*' for tok in tokens)


def build_fts_or_query(query: str) -> str:
    tokens = [t for t in re.split(r"[^a-z0-9]+", normalize_text(query)) if t]
    if not tokens:
        return ""
    return " OR ".join(f'"{tok}"*' for tok in tokens)


def semantic_vector(norm_text: str) -> Counter:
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


def cosine_similarity(v1: Counter, v2: Counter) -> float:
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


def rotate_backups(backups_dir: Union[str, Path], *, keep: int = 10, pattern: str = "brain.*.db") -> List[str]:
    """Prune older DB backups while always preserving at least `keep` (min 1) newest files (DATA-03)."""
    bdir = Path(backups_dir).expanduser().resolve()
    if not bdir.is_dir():
        return []
    keep_n = max(1, int(keep))
    files = sorted(bdir.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    removed: List[str] = []
    for old in files[keep_n:]:
        try:
            old.unlink()
            removed.append(old.name)
        except OSError:
            continue
    return removed


def restore_sqlite_db(backup_path: Union[str, Path], target_db_path: Union[str, Path]) -> Dict[str, Any]:
    """
    Verify a backup SQLite DB (integrity_check + schema presence) before restoring
    it over `target_db_path` atomically (DATA-03). Never corrupts live DB on invalid backup.
    """
    bak = Path(backup_path).expanduser().resolve()
    target = Path(target_db_path).expanduser().resolve()
    if not bak.is_file():
        raise FileNotFoundError(f"Backup file not found: {bak}")

    conn = sqlite3.connect(str(bak), timeout=15.0)
    try:
        chk = conn.execute("PRAGMA integrity_check").fetchone()
        if not chk or str(chk[0]).lower() != "ok":
            raise ValueError(f"Backup failed integrity_check: {chk}")
        tables = {
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "memories" not in tables:
            raise ValueError("Backup is missing required 'memories' table; restore aborted.")
        count = int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"Backup file is corrupted or not a valid SQLite DB: {exc}") from exc
    finally:
        conn.close()

    res = backup_sqlite_db(bak, target)
    return {"ok": True, "restored_to": res["backup_path"], "memories_count": count, "integrity": "ok"}


__all__ = [
    "CONCEPT_CLUSTERS",
    "TR_CHAR_MAP",
    "backup_sqlite_db",
    "build_fts_or_query",
    "build_fts_query",
    "cosine_similarity",
    "normalize_text",
    "redact_write_secrets",
    "restore_sqlite_db",
    "rotate_backups",
    "semantic_vector",
]

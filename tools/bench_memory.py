#!/usr/bin/env python3
"""
Memory Retrieval Quality & Scale Benchmark (`tools/bench_memory.py`).

Measures:
1. Bilingual (TR/EN) Golden Retrieval Quality: Recall@5 and MRR across exact,
   diacritic-normalized, partial-token, cross-project, and conceptual queries.
2. Scale Latency Benchmark: p50 / p95 search latency (ms) on N synthetic records
   (default 1,000; configurable via `--scale 5000`) to verify bounded fallback
   and FTS5 index performance (DATA-04 & DATA-06).
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory.brain_store import BrainStore

GOLDEN_CORPUS: List[Dict[str, Any]] = [
    {
        "project_name": "ChronicleOps",
        "title": "HttpOnly Cookie and Double-Submit CSRF Guard",
        "category": "backend_module",
        "tags": ["cookie", "csrf", "httponly", "auth"],
        "summary": "Stateless HttpOnly session guard with PBKDF2-SHA256 hashing and rate limiting.",
        "content": "Validates X-CSRF-Token on all state-mutating endpoints.",
    },
    {
        "project_name": "ChronicleOps",
        "title": "OLED Matte Dark Design Tokens",
        "category": "design_system",
        "tags": ["dark-mode", "tokens", "css", "wcag"],
        "summary": "High-contrast matte obsidian surfaces with 5.9:1 muted text contrast.",
        "content": "--color-canvas: #08090b; --color-fg-muted: #8b93a1;",
    },
    {
        "project_name": "PulseGate",
        "title": "SSRF Private IP and Metadata Blocker",
        "category": "backend_module",
        "tags": ["ssrf", "security", "hmac"],
        "summary": "Resolves DNS and blocks loopback, RFC1918, and 169.254.169.254 metadata IPs.",
        "content": "Re-validates every HTTP redirect destination.",
    },
    {
        "project_name": "ShopTR",
        "title": "Türkçe Arama ve FTS5 Migrasyon Şeması",
        "category": "architecture",
        "tags": ["sqlite", "fts5", "migration", "turkce"],
        "summary": "WAL modunda çevrimiçi yedekleme ve PRAGMA user_version şema geçişi.",
        "content": "Triggers sync memories_fts on insert, update, delete.",
    },
    {
        "project_name": "EdgeAPI",
        "title": "Multi-Stage Non-Root Docker & Nginx Hardening",
        "category": "workflow",
        "tags": ["docker", "nginx", "infra", "ci"],
        "summary": "Drops root privileges, enables server_tokens off, and adds HEALTHCHECK.",
        "content": "Uses python:3.11-slim builder + unprivileged runtime stage.",
    },
]

GOLDEN_QUERIES: List[Tuple[str, str]] = [
    ("oturum güvenliği", "HttpOnly Cookie and Double-Submit CSRF Guard"),
    ("koyu tema tasarım token", "OLED Matte Dark Design Tokens"),
    ("metadata ip blocker", "SSRF Private IP and Metadata Blocker"),
    ("şema geçişi sqlite", "Türkçe Arama ve FTS5 Migrasyon Şeması"),
    ("non-root container nginx", "Multi-Stage Non-Root Docker & Nginx Hardening"),
    ("double submit csrf", "HttpOnly Cookie and Double-Submit CSRF Guard"),
]


def evaluate_golden_quality() -> Dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        store = BrainStore(Path(tmp) / "golden.db")
        for doc in GOLDEN_CORPUS:
            store.save_memory(**doc)

        hits_at_5 = 0
        rr_sum = 0.0
        details: List[Dict[str, Any]] = []
        for q, expected_title in GOLDEN_QUERIES:
            results = store.search_memory(q, limit=5)
            titles = [r["title"] for r in results]
            rank = (titles.index(expected_title) + 1) if expected_title in titles else 0
            if rank > 0:
                hits_at_5 += 1
                rr_sum += 1.0 / rank
            details.append({"query": q, "expected": expected_title, "rank": rank})

        n = len(GOLDEN_QUERIES)
        return {
            "queries": n,
            "recall_at_5": round(hits_at_5 / n, 4),
            "mrr": round(rr_sum / n, 4),
            "details": details,
        }


def benchmark_scale(record_count: int = 1000) -> Dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        store = BrainStore(Path(tmp) / "scale.db")
        # Fast bulk insert using BrainStore.import_json (single transaction)
        mems = [
            {
                "id": i + 1,
                "project_name": f"Project{i % 20}",
                "title": f"Module Pattern #{i} Auth Cache Index",
                "category": "backend_module" if i % 2 == 0 else "architecture",
                "tags": ["perf", f"mod-{i % 15}"],
                "summary": f"Synthetic benchmark entry {i} covering caching, SQL indexing, and retries.",
                "content": f"Detailed body for entry {i}.",
            }
            for i in range(record_count)
        ]
        t0 = time.perf_counter()
        store.import_json({"schema_version": 1, "memories": mems, "links": []})
        ingest_ms = round((time.perf_counter() - t0) * 1000, 1)

        latencies: List[float] = []
        sample_queries = [
            "auth cache",
            "sql indexing",
            "oturum güvenliği",
            "nonexistent conceptual query xyz",
            "pattern 42",
        ] * 4
        for q in sample_queries:
            s = time.perf_counter()
            store.search_memory(q, limit=10)
            latencies.append((time.perf_counter() - s) * 1000)

        latencies.sort()
        p50 = round(latencies[len(latencies) // 2], 2)
        p95 = round(latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))], 2)
        return {
            "records": record_count,
            "ingest_ms": ingest_ms,
            "queries_run": len(latencies),
            "p50_ms": p50,
            "p95_ms": p95,
        }


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Evaluate engram-hub memory retrieval quality & scale latency")
    p.add_argument("--scale", type=int, default=1000, help="Number of synthetic records for scale benchmark")
    args = p.parse_args(argv)
    report = {
        "golden_quality": evaluate_golden_quality(),
        "scale_benchmark": benchmark_scale(args.scale),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

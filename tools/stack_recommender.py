#!/usr/bin/env python3
"""
Stack & Profile Recommender.

Analyzes a target project directory via `project_scanner.py` + file extensions,
recommends the best `profiles/*.json`, matching skills, auditors to run, and
relevant cross-project memories already stored in `agent-brain`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from installer_core import discover_profiles
from memory.brain_store import BrainStore
from tools.project_scanner import scan_project


def recommend_stack(
    target_dir: str | Path,
    *,
    repo_root: Path = REPO_ROOT,
    db_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    scan = scan_project(target_dir, max_depth=3, max_entries=80)
    exts: Set[str] = set(scan.get("file_types", {}).keys())
    stack: Set[str] = set(scan.get("tech_stack", []))
    py_deps = {d.lower() for d in scan.get("dependencies", {}).get("python", [])}
    js_deps = {d.lower() for d in scan.get("dependencies", {}).get("javascript", [])}

    # Score candidate profiles
    scores: Dict[str, int] = {
        "fullstack-web": 0,
        "systems-cpp-rust": 0,
        "ai-ml-python": 0,
        "cloud-go-devops": 0,
        "mobile-desktop": 0,
        "game-dev-graphics": 0,
        "minimal-core": 1,
    }
    recommended_skills: Set[str] = {"debugger-rootcause", "qa-code-reviewer", "security-auditor", "memory-curator"}

    if {"React", "Next.js", "Vite", "Vue", "Svelte", "Tailwind CSS"} & stack or {".tsx", ".jsx", ".html", ".css"} & exts:
        scores["fullstack-web"] += 5
        recommended_skills.update(["frontend-craft", "accessibility-a11y", "humanizer-copy", "typescript-node-craft"])
    if {"FastAPI", "Django", "Flask", "Express", "NestJS"} & stack:
        scores["fullstack-web"] += 4
        recommended_skills.update(["backend-architect", "fullstack-integrator", "sql-database-architect"])
    if ".php" in exts:
        scores["fullstack-web"] += 5
        recommended_skills.update(["php-modern-backend", "sql-database-architect"])
    if {"Rust"} & stack or ".rs" in exts or {".cpp", ".cc", ".c", ".hpp"} & exts:
        scores["systems-cpp-rust"] += 6
        if ".rs" in exts:
            recommended_skills.add("rust-systems-craft")
        if {".cpp", ".cc", ".c", ".hpp"} & exts:
            recommended_skills.add("cpp-modern-systems")
    if {"torch", "transformers", "scikit-learn", "polars", "duckdb", "langchain", "openai"} & py_deps:
        scores["ai-ml-python"] += 7
        recommended_skills.update(["python-systems-craft", "ai-ml-engineering", "llm-rag-agent-builder"])
    elif "Python" in stack:
        scores["ai-ml-python"] += 2
        recommended_skills.add("python-systems-craft")
    if "Go" in stack or ".go" in exts:
        scores["cloud-go-devops"] += 6
        recommended_skills.update(["go-concurrency-craft", "observability-sre"])
    if "Docker" in stack or "GitHub Actions" in stack:
        scores["cloud-go-devops"] += 2
        recommended_skills.update(["devops-infra", "cloud-linux-networking"])
    if {"react-native", "expo", "electron", "@tauri-apps/api"} & js_deps or ".dart" in exts or ".cs" in exts:
        scores["mobile-desktop"] += 6
        if {"react-native", "expo"} & js_deps or ".dart" in exts:
            recommended_skills.add("mobile-crossplatform")
        if {"electron", "@tauri-apps/api"} & js_deps:
            recommended_skills.add("desktop-app-craft")
        if ".cs" in exts:
            recommended_skills.add("csharp-dotnet-craft")
    if {".glsl", ".hlsl", ".wgsl"} & exts:
        scores["game-dev-graphics"] += 8
        recommended_skills.add("game-dev-graphics")

    best_profile = max(scores.items(), key=lambda kv: kv[1])[0]
    profiles = discover_profiles(repo_root)
    prof_obj = profiles.get(best_profile, {})
    recommended_auditors = prof_obj.get("auditors", ["secret_scanner", "security_code_auditor", "code_quality_auditor"])

    # Query agent-brain for matching memories
    brain_matches: List[Dict[str, Any]] = []
    try:
        store = BrainStore(db_path)
        query_terms = " ".join(list(stack)[:4]) or best_profile.replace("-", " ")
        brain_matches = store.search_memory(query_terms, limit=5)
    except Exception:
        brain_matches = []

    return {
        "project_name": scan["project_name"],
        "target": scan["root_path"],
        "detected_stack": scan["tech_stack"],
        "recommended_profile": best_profile,
        "profile_title": prof_obj.get("title", best_profile),
        "recommended_skills": sorted(recommended_skills),
        "recommended_auditors": recommended_auditors,
        "matching_brain_memories": [
            {"id": m["id"], "project_name": m["project_name"], "title": m["title"], "category": m["category"]}
            for m in brain_matches
        ],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Recommend profile, skills, auditors, and brain memories for a project")
    p.add_argument("target", nargs="?", default=".")
    p.add_argument("--db", default=None)
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)

    res = recommend_stack(args.target, db_path=args.db)
    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"Project: {res['project_name']}")
        print(f"Detected Stack     : {', '.join(res['detected_stack']) or 'Generic'}")
        print(f"Recommended Profile: {res['recommended_profile']} ({res['profile_title']})")
        print(f"Recommended Skills : {', '.join(res['recommended_skills'])}")
        print(f"Auditors           : {', '.join(res['recommended_auditors'])}")
        print(f"Brain Matches      : {len(res['matching_brain_memories'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

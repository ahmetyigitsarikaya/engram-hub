#!/usr/bin/env python3
"""
Context Packer — Builds Compact Specialist Subagent Context Bundles.

Selects relevant skills (explicitly or via keyword routing), queries agent-brain
for matching cross-project memories, and packs them into a token-budgeted
Markdown or JSON envelope ready for subagent delegation.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory.brain_store import BrainStore, normalize_text

DEFAULT_SKILLS_DIR = REPO_ROOT / "skills"


def _parse_frontmatter(text: str) -> Dict[str, Any]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return {}
    block = m.group(1)
    meta: Dict[str, Any] = {"triggers": []}
    in_triggers = False
    for line in block.splitlines():
        if re.match(r"^name\s*:", line):
            meta["name"] = line.split(":", 1)[1].strip()
            in_triggers = False
        elif re.match(r"^priority\s*:", line):
            meta["priority"] = line.split(":", 1)[1].strip()
            in_triggers = False
        elif re.match(r"^triggers\s*:", line):
            in_triggers = True
        elif in_triggers and line.strip().startswith("-"):
            meta["triggers"].append(line.strip().lstrip("-").strip())
        elif not line.startswith(" ") and ":" in line:
            in_triggers = False
    return meta


def discover_skills(skills_dir: Path = DEFAULT_SKILLS_DIR) -> Dict[str, Dict[str, Any]]:
    found: Dict[str, Dict[str, Any]] = {}
    if not skills_dir.exists():
        return found
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        content = skill_md.read_text(encoding="utf-8", errors="replace")
        meta = _parse_frontmatter(content)
        name = meta.get("name") or skill_md.parent.name
        found[name] = {
            "name": name,
            "path": str(skill_md),
            "triggers": meta.get("triggers", []),
            "priority": meta.get("priority", "medium"),
            "content": content,
        }
    return found


def auto_select_skills(task: str, available: Dict[str, Dict[str, Any]], max_skills: int = 3) -> List[str]:
    norm_task = normalize_text(task)
    scored: List[tuple[int, str]] = []
    for name, info in available.items():
        score = 0
        if normalize_text(name.replace("-", " ")) in norm_task:
            score += 5
        for trig in info.get("triggers", []):
            nt = normalize_text(trig)
            if nt and nt in norm_task:
                score += 2
        if score > 0:
            scored.append((score, name))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [name for _, name in scored[:max_skills]]


def pack_context(
    *,
    task: str,
    skills: Optional[List[str]] = None,
    memory_query: Optional[str] = None,
    project_name: Optional[str] = None,
    memory_limit: int = 5,
    max_chars: int = 16000,
    skills_dir: Path = DEFAULT_SKILLS_DIR,
    db_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    available = discover_skills(skills_dir)
    chosen_names = skills if skills else auto_select_skills(task, available)
    selected_skills = [available[n] for n in chosen_names if n in available]

    store = BrainStore(db_path)
    memories: List[Dict[str, Any]] = []
    if project_name and not memory_query:
        memories = store.recall_project(project_name, limit=memory_limit)["memories"]
    elif memory_query or task:
        q = memory_query or task
        memories = store.search_memory(
            q,
            project_name=project_name,
            limit=memory_limit,
            include_content=True,
        )

    sections: List[str] = [
        "# Subagent Context Pack",
        f"## Objective\n{task.strip()}",
    ]

    if memories:
        mem_lines = ["## Recalled Persistent Memories"]
        for m in memories:
            mem_lines.append(
                f"### #{m['id']} [{m['category']}] {m['project_name']} — {m['title']}"
            )
            if m.get("summary"):
                mem_lines.append(m["summary"])
            if m.get("code_snippet"):
                mem_lines.append(f"```\n{m['code_snippet'][:1200]}\n```")
        sections.append("\n".join(mem_lines))

    if selected_skills:
        skill_lines = ["## Active Skill Instructions"]
        per_skill_budget = max(1500, (max_chars - len("\n\n".join(sections))) // max(1, len(selected_skills)))
        for sk in selected_skills:
            body = sk["content"].strip()
            if len(body) > per_skill_budget:
                body = body[:per_skill_budget].rstrip() + "\n... (truncated to fit context budget)"
            skill_lines.append(f"<!-- skill: {sk['name']} -->\n{body}")
        sections.append("\n\n".join(skill_lines))

    packed_markdown = "\n\n---\n\n".join(sections)
    if len(packed_markdown) > max_chars:
        packed_markdown = packed_markdown[:max_chars].rstrip() + "\n... (budget cap reached)"

    return {
        "task": task,
        "selected_skills": [s["name"] for s in selected_skills],
        "memories_included": [
            {"id": m["id"], "project_name": m["project_name"], "title": m["title"], "category": m["category"]}
            for m in memories
        ],
        "char_count": len(packed_markdown),
        "packed_markdown": packed_markdown,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pack selected skills and memories for a subagent")
    parser.add_argument("--task", required=True, help="Task objective for the subagent")
    parser.add_argument("--skills", default="", help="Comma-separated skill names (auto-routed if omitted)")
    parser.add_argument("--memory-query", default=None, help="Explicit query for agent-brain")
    parser.add_argument("--project", default=None, help="Optional project name filter/recall")
    parser.add_argument("--memory-limit", type=int, default=5)
    parser.add_argument("--max-chars", type=int, default=16000)
    parser.add_argument("--db", default=None)
    parser.add_argument("--json", dest="as_json", action="store_true")
    args = parser.parse_args(argv)

    skill_list = [s.strip() for s in args.skills.split(",") if s.strip()] or None
    bundle = pack_context(
        task=args.task,
        skills=skill_list,
        memory_query=args.memory_query,
        project_name=args.project,
        memory_limit=args.memory_limit,
        max_chars=args.max_chars,
        db_path=args.db,
    )
    if args.as_json:
        print(json.dumps(bundle, indent=2, ensure_ascii=False))
    else:
        print(bundle["packed_markdown"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
Multi-IDE Export Generator (`tools/ide_exporter.py`).

Antigravity remains the primary live target via `install.py`. This exporter
projects any active engram-hub profile into clean workspace configs for:
- `cursor`: `.cursor/rules/<skill>.mdc` + `.cursor/rules/engram-core.mdc`
- `claude`: `CLAUDE.md` + `.claude/skills/<skill>/SKILL.md`
- `agents`: generic `AGENTS.md`
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from installer_core import discover_profiles, discover_repo_skills


def _resolve_profile_skills(repo_root: Path, profile_name: str) -> List[str]:
    profiles = discover_profiles(repo_root)
    all_skills = [s for s in discover_repo_skills(repo_root) if not s.startswith("community-")]
    if profile_name == "all" or profile_name not in profiles:
        return all_skills
    ps = profiles[profile_name].get("skills", ["*"])
    if "*" in ps:
        return all_skills
    return [s for s in all_skills if s in set(ps)]


def export_for_ide(
    target_dir: str | Path,
    *,
    ide: str,
    profile: str = "all",
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    dest = Path(target_dir).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    skills = _resolve_profile_skills(repo_root, profile)
    agents_src = (repo_root / "AGENTS.md").read_text(encoding="utf-8") if (repo_root / "AGENTS.md").exists() else ""
    written: List[str] = []

    if ide == "cursor":
        rules_dir = dest / ".cursor" / "rules"
        rules_dir.mkdir(parents=True, exist_ok=True)
        core_mdc = rules_dir / "engram-core.mdc"
        core_mdc.write_text(
            f"---\ndescription: engram-hub core operating rules ({profile})\nalwaysApply: true\n---\n\n{agents_src}\n",
            encoding="utf-8",
        )
        written.append(str(core_mdc))
        for sk in skills:
            sk_md = repo_root / "skills" / sk / "SKILL.md"
            if sk_md.exists():
                out_f = rules_dir / f"{sk}.mdc"
                out_f.write_text(sk_md.read_text(encoding="utf-8"), encoding="utf-8")
                written.append(str(out_f))
    elif ide == "claude":
        claude_md = dest / "CLAUDE.md"
        claude_md.write_text(
            f"# Claude Code Operating Rules (Exported from engram-hub profile: `{profile}`)\n\n{agents_src}\n",
            encoding="utf-8",
        )
        written.append(str(claude_md))
        c_skills = dest / ".claude" / "skills"
        c_skills.mkdir(parents=True, exist_ok=True)
        for sk in skills:
            src_dir = repo_root / "skills" / sk
            if src_dir.is_dir():
                dst_dir = c_skills / sk
                if dst_dir.exists():
                    shutil.rmtree(dst_dir)
                shutil.copytree(src_dir, dst_dir)
                written.append(str(dst_dir / "SKILL.md"))
    elif ide == "agents":
        out_agents = dest / "AGENTS.md"
        skill_list = "\n".join(f"- `{s}`" for s in skills)
        out_agents.write_text(
            f"{agents_src.rstrip()}\n\n## Active Profile (`{profile}`)\n{skill_list}\n",
            encoding="utf-8",
        )
        written.append(str(out_agents))
    else:
        raise ValueError(f"Unsupported IDE target: {ide}. Choose from: cursor, claude, agents")

    return {
        "ok": True,
        "ide": ide,
        "profile": profile,
        "target_dir": str(dest),
        "skills_exported": len(skills),
        "files_written": len(written),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Export engram-hub profile rules/skills for Cursor, Claude Code, or AGENTS.md")
    p.add_argument("--ide", required=True, choices=("cursor", "claude", "agents"))
    p.add_argument("--profile", default="all")
    p.add_argument("--target", default=".")
    args = p.parse_args(argv)
    print(json.dumps(export_for_ide(args.target, ide=args.ide, profile=args.profile), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

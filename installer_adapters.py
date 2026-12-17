#!/usr/bin/env python3
"""
IDE Adapter, Marked Rules & Repository Discovery Helpers (`installer_adapters.py`).

Pure Python stdlib module imported by `installer_core.py` to keep installation,
profile filtering, and Antigravity layout discovery modular and low-complexity.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

MARKER_START = "<!-- AISKILLSET:START -->"
MARKER_END = "<!-- AISKILLSET:END -->"


def get_home_dir(home_dir: Optional[Path] = None) -> Path:
    return Path(home_dir).expanduser().resolve() if home_dir is not None else Path.home().resolve()


def normalize_posix_path(path: Path | str) -> str:
    return str(Path(path).resolve()).replace("\\", "/")


def _read_json_obj(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8-sig").strip()
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}, got {type(data).__name__}")
    return data


def build_global_rules_block(repo_root: Path, version: str) -> str:
    """Build the lean global rules block injected into Antigravity's GEMINI.md."""
    agents_md = repo_root / "AGENTS.md"
    body = agents_md.read_text(encoding="utf-8").strip() if agents_md.exists() else ""
    body = re.sub(r"^---\s*\n.*?\n---\s*\n", "", body, count=1, flags=re.DOTALL).strip()
    repo_posix = normalize_posix_path(repo_root)
    header = f"{MARKER_START}\n<!-- version: {version} | repo_root: {repo_posix} -->\n\n"
    footer = f"\n\n<!-- Managed by AiSkillSet (v{version}). Do not edit inside markers. -->\n{MARKER_END}"
    return header + body + footer


def inject_marked_block(existing_text: str, new_block: str) -> str:
    """Replace existing AISKILLSET marker block or append cleanly without touching user content."""
    pattern = re.compile(re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END), re.DOTALL)
    if pattern.search(existing_text):
        updated = pattern.sub(lambda _m: new_block, existing_text, count=1)
        return updated.rstrip() + "\n"
    if not existing_text.strip():
        return new_block + "\n"
    return existing_text.rstrip() + "\n\n" + new_block + "\n"


def remove_marked_block(existing_text: str) -> Tuple[str, bool]:
    """Remove only the AISKILLSET marker block, leaving all user rules untouched."""
    pattern = re.compile(r"\n*" + re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END) + r"\n*", re.DOTALL)
    if not pattern.search(existing_text):
        return existing_text, False
    cleaned = pattern.sub("\n\n", existing_text, count=1).strip()
    return (cleaned + "\n") if cleaned else "", True


class AntigravityAdapter:
    """Path discovery and configuration layout for Google Antigravity."""

    ide_name = "antigravity"

    @staticmethod
    def detect_paths(home_dir: Optional[Path] = None) -> Dict[str, str]:
        home = get_home_dir(home_dir)
        gemini_root = home / ".gemini"
        config_dir = gemini_root / "config"
        skills_dir = config_dir / "skills"
        config_gemini_md = config_dir / "GEMINI.md"
        root_gemini_md = gemini_root / "GEMINI.md"
        global_rules = (
            root_gemini_md if (not config_gemini_md.exists() and root_gemini_md.exists()) else config_gemini_md
        )
        return {
            "config_dir": str(config_dir),
            "skills_dir": str(skills_dir),
            "skills_json": str(config_dir / "skills.json"),
            "workflows_dir": str(skills_dir),
            "global_rules": str(global_rules),
            "mcp_config": str(config_dir / "mcp_config.json"),
        }


def discover_profiles(repo_root: Path) -> Dict[str, Dict[str, Any]]:
    pdir = repo_root / "profiles"
    found: Dict[str, Dict[str, Any]] = {}
    if not pdir.exists():
        return found
    for f in sorted(pdir.glob("*.json")):
        try:
            data = _read_json_obj(f)
            found[str(data.get("name") or f.stem)] = data
        except Exception:
            continue
    return found


def resolve_profile_disabled_skills(repo_root: Path, profile_name: str) -> List[str]:
    profiles = discover_profiles(repo_root)
    if profile_name not in profiles:
        raise ValueError(
            f"Unknown profile '{profile_name}'. Available: {', '.join(sorted(profiles.keys()))}"
        )
    all_skills = discover_repo_skills(repo_root)
    prof_skills = profiles[profile_name].get("skills", ["*"])
    if "*" in prof_skills:
        return []
    allowed = set(prof_skills)
    return sorted(s for s in all_skills if s not in allowed)


def discover_repo_skills(repo_root: Path) -> List[str]:
    skills_dir = repo_root / "skills"
    if not skills_dir.exists():
        return []
    return sorted(d.name for d in skills_dir.iterdir() if d.is_dir() and (d / "SKILL.md").exists())


def discover_repo_workflows(repo_root: Path) -> List[str]:
    wf_dir = repo_root / "workflows"
    if not wf_dir.exists():
        return []
    return sorted(f.stem for f in wf_dir.glob("*.md") if f.is_file())

#!/usr/bin/env python3
"""
Multi-IDE Workspace Export Generator (`tools/ide_exporter.py`).

Projects any active engram-hub profile (rules, skills, and local `agent-brain`
MCP server config) into clean project-level configs for:
- `cursor`   : `.cursor/rules/engram-core.mdc` + `.cursor/rules/<skill>.mdc` + `.cursor/mcp.json`
- `claude`   : `CLAUDE.md` + `.claude/skills/<skill>/SKILL.md` + `.mcp.json`
- `codex`    : `AGENTS.md` + `.codex/skills/<skill>/SKILL.md` + `.codex/config.toml`
- `opencode` : `AGENTS.md` + `.opencode/skills/<skill>/SKILL.md` + `opencode.json`
- `windsurf` : `.windsurfrules` + `.windsurf/rules/<skill>.md`
- `vscode`   : `.github/copilot-instructions.md` + `.github/skills/<skill>/SKILL.md` + `.vscode/mcp.json`
- `agents`   : generic `AGENTS.md`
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

from installer_adapters import normalize_posix_path
from installer_core import discover_profiles, discover_repo_skills

SUPPORTED_EXPORT_IDES = ("cursor", "claude", "codex", "opencode", "windsurf", "vscode", "agents")


def _resolve_profile_skills(repo_root: Path, profile_name: str) -> List[str]:
    profiles = discover_profiles(repo_root)
    all_skills = [s for s in discover_repo_skills(repo_root) if not s.startswith("community-")]
    if profile_name == "all" or profile_name not in profiles:
        return all_skills
    ps = profiles[profile_name].get("skills", ["*"])
    if "*" in ps:
        return all_skills
    return [s for s in all_skills if s in set(ps)]


def _copy_skill_tree(repo_root: Path, skills: List[str], target_skills_dir: Path) -> List[str]:
    written: List[str] = []
    target_skills_dir.mkdir(parents=True, exist_ok=True)
    for sk in skills:
        src_dir = repo_root / "skills" / sk
        if src_dir.is_dir():
            dst_dir = target_skills_dir / sk
            if dst_dir.exists():
                shutil.rmtree(dst_dir)
            shutil.copytree(src_dir, dst_dir)
            written.append(str(dst_dir / "SKILL.md"))
    return written


def _merge_json_file(path: Path, updater: Any) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: Dict[str, Any] = {}
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict):
                existing = raw
        except Exception:
            existing = {}
    updater(existing)
    path.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return str(path)


def _export_cursor(dest: Path, repo_root: Path, skills: List[str], agents_src: str, profile: str, py_exe: str, mcp_script: str) -> List[str]:
    written: List[str] = []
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
    written.append(
        _merge_json_file(
            dest / ".cursor" / "mcp.json",
            lambda d: d.setdefault("mcpServers", {}).__setitem__(
                "agent-brain", {"command": py_exe, "args": [mcp_script]}
            ),
        )
    )
    return written


def _export_claude(dest: Path, repo_root: Path, skills: List[str], agents_src: str, profile: str, py_exe: str, mcp_script: str) -> List[str]:
    written: List[str] = []
    claude_md = dest / "CLAUDE.md"
    claude_md.write_text(
        f"# Claude Code Operating Rules (Exported from engram-hub profile: `{profile}`)\n\n{agents_src}\n",
        encoding="utf-8",
    )
    written.append(str(claude_md))
    written.extend(_copy_skill_tree(repo_root, skills, dest / ".claude" / "skills"))
    written.append(
        _merge_json_file(
            dest / ".mcp.json",
            lambda d: d.setdefault("mcpServers", {}).__setitem__(
                "agent-brain", {"type": "stdio", "command": py_exe, "args": [mcp_script]}
            ),
        )
    )
    return written


def _export_codex(dest: Path, repo_root: Path, skills: List[str], agents_src: str, profile: str, py_exe: str, mcp_script: str) -> List[str]:
    written: List[str] = []
    skill_list = "\n".join(f"- `{s}`" for s in skills)
    out_agents = dest / "AGENTS.md"
    out_agents.write_text(
        f"{agents_src.rstrip()}\n\n## Active Profile (`{profile}`)\n{skill_list}\n",
        encoding="utf-8",
    )
    written.append(str(out_agents))
    written.extend(_copy_skill_tree(repo_root, skills, dest / ".codex" / "skills"))
    cfg_toml = dest / ".codex" / "config.toml"
    cfg_toml.parent.mkdir(parents=True, exist_ok=True)
    cfg_toml.write_text(
        f'# Managed by engram-hub\n[mcp_servers.agent-brain]\ncommand = "{py_exe}"\nargs = ["{mcp_script}"]\n',
        encoding="utf-8",
    )
    written.append(str(cfg_toml))
    return written


def _export_opencode(dest: Path, repo_root: Path, skills: List[str], agents_src: str, profile: str, py_exe: str, mcp_script: str) -> List[str]:
    written: List[str] = []
    skill_list = "\n".join(f"- `{s}`" for s in skills)
    out_agents = dest / "AGENTS.md"
    out_agents.write_text(
        f"{agents_src.rstrip()}\n\n## Active Profile (`{profile}`)\n{skill_list}\n",
        encoding="utf-8",
    )
    written.append(str(out_agents))
    written.extend(_copy_skill_tree(repo_root, skills, dest / ".opencode" / "skills"))
    written.append(
        _merge_json_file(
            dest / "opencode.json",
            lambda d: d.setdefault("mcp", {}).__setitem__(
                "agent-brain", {"type": "local", "command": [py_exe, mcp_script], "enabled": True}
            ),
        )
    )
    return written


def _export_windsurf(dest: Path, repo_root: Path, skills: List[str], agents_src: str, profile: str) -> List[str]:
    written: List[str] = []
    ws_rules = dest / ".windsurfrules"
    ws_rules.write_text(
        f"# Windsurf Operating Rules (Exported from engram-hub profile: `{profile}`)\n\n{agents_src}\n",
        encoding="utf-8",
    )
    written.append(str(ws_rules))
    rules_dir = dest / ".windsurf" / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    for sk in skills:
        sk_md = repo_root / "skills" / sk / "SKILL.md"
        if sk_md.exists():
            out_f = rules_dir / f"{sk}.md"
            out_f.write_text(sk_md.read_text(encoding="utf-8"), encoding="utf-8")
            written.append(str(out_f))
    return written


def _export_vscode(dest: Path, repo_root: Path, skills: List[str], agents_src: str, profile: str, py_exe: str, mcp_script: str) -> List[str]:
    written: List[str] = []
    gh_dir = dest / ".github"
    gh_dir.mkdir(parents=True, exist_ok=True)
    instr = gh_dir / "copilot-instructions.md"
    instr.write_text(
        f"# Copilot Operating Rules (Exported from engram-hub profile: `{profile}`)\n\n{agents_src}\n",
        encoding="utf-8",
    )
    written.append(str(instr))
    written.extend(_copy_skill_tree(repo_root, skills, gh_dir / "skills"))
    written.append(
        _merge_json_file(
            dest / ".vscode" / "mcp.json",
            lambda d: d.setdefault("servers", {}).__setitem__(
                "agent-brain", {"type": "stdio", "command": py_exe, "args": [mcp_script]}
            ),
        )
    )
    return written


def export_for_ide(
    target_dir: str | Path,
    *,
    ide: str,
    profile: str = "all",
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    dest = Path(target_dir).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    resolved_profile = profile or "all"
    skills = _resolve_profile_skills(repo_root, resolved_profile)
    agents_src = (repo_root / "AGENTS.md").read_text(encoding="utf-8") if (repo_root / "AGENTS.md").exists() else ""
    py_exe = normalize_posix_path(Path(sys.executable))
    mcp_script = normalize_posix_path(repo_root / "memory" / "mcp_server.py")

    if ide == "cursor":
        written = _export_cursor(dest, repo_root, skills, agents_src, resolved_profile, py_exe, mcp_script)
    elif ide == "claude":
        written = _export_claude(dest, repo_root, skills, agents_src, resolved_profile, py_exe, mcp_script)
    elif ide == "codex":
        written = _export_codex(dest, repo_root, skills, agents_src, resolved_profile, py_exe, mcp_script)
    elif ide == "opencode":
        written = _export_opencode(dest, repo_root, skills, agents_src, resolved_profile, py_exe, mcp_script)
    elif ide == "windsurf":
        written = _export_windsurf(dest, repo_root, skills, agents_src, resolved_profile)
    elif ide == "vscode":
        written = _export_vscode(dest, repo_root, skills, agents_src, resolved_profile, py_exe, mcp_script)
    elif ide == "agents":
        out_agents = dest / "AGENTS.md"
        skill_list = "\n".join(f"- `{s}`" for s in skills)
        out_agents.write_text(
            f"{agents_src.rstrip()}\n\n## Active Profile (`{resolved_profile}`)\n{skill_list}\n",
            encoding="utf-8",
        )
        written = [str(out_agents)]
    else:
        raise ValueError(f"Unsupported IDE target: {ide}. Choose from: {', '.join(SUPPORTED_EXPORT_IDES)}")

    return {
        "ok": True,
        "ide": ide,
        "profile": resolved_profile,
        "target_dir": str(dest),
        "skills_exported": len(skills),
        "files_written": len(written),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Export engram-hub profile rules, skills & MCP config for Cursor, Claude Code, Codex, OpenCode, Windsurf, VS Code, or AGENTS.md"
    )
    p.add_argument("--ide", required=True, choices=SUPPORTED_EXPORT_IDES)
    p.add_argument("--profile", default="all")
    p.add_argument("--target", default=".")
    args = p.parse_args(argv)
    print(json.dumps(export_for_ide(args.target, ide=args.ide, profile=args.profile), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

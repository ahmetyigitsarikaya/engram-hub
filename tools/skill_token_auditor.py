#!/usr/bin/env python3
"""
Skill & Routing Token Integrity Auditor (engram-hub Self-Guardian).

Validates every `skills/*/SKILL.md`:
- Required YAML frontmatter fields (name, description, triggers, tools, priority)
- Approximate token count budget (warns when SKILL.md > 1,500 tokens)
- Broken relative links to `references/` or `templates/`
- Presence in `orchestrator/ROUTING_INDEX.md` and duplicate trigger detection
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.audit_schema import (
    add_common_cli_args,
    build_report,
    emit_report,
    make_finding,
    should_fail,
)

REQUIRED_FM_KEYS = ("name", "description", "triggers", "tools", "priority")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\((\./[^)#]+)\)")


def _parse_fm(text: str) -> Dict[str, Any]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return {}
    block = m.group(1)
    out: Dict[str, Any] = {"_keys": set(), "triggers": []}
    in_triggers = False
    for line in block.splitlines():
        km = re.match(r"^([a-zA-Z0-9_-]+)\s*:", line)
        if km:
            key = km.group(1)
            out["_keys"].add(key)
            if key == "name":
                out["name"] = line.split(":", 1)[1].strip().strip("\"'")
            in_triggers = key == "triggers"
        elif in_triggers and line.strip().startswith("-"):
            out["triggers"].append(line.strip().lstrip("-").strip().lower())
    return out


def audit_skills(target: str | Path, *, max_tokens: int = 1500) -> Dict[str, Any]:
    root = Path(target).expanduser().resolve()
    skills_dir = root / "skills" if (root / "skills").is_dir() else root
    findings: List[Dict[str, Any]] = []
    skill_metrics: List[Dict[str, Any]] = []

    routing_path = root / "orchestrator" / "ROUTING_INDEX.md"
    routing_text = routing_path.read_text(encoding="utf-8", errors="replace") if routing_path.exists() else ""

    trigger_owners: Dict[str, List[str]] = {}

    if not skills_dir.exists():
        findings.append(make_finding(
            fid="SKL-000", severity="critical", category="skill", file="skills", line=1,
            rule="MISSING_SKILLS_DIR", message=f"Skills directory not found at `{skills_dir}`.",
        ))
        return build_report(tool="skill_token_auditor", target=root, findings=findings, extra={"skills": []})

    for sd in sorted(d for d in skills_dir.iterdir() if d.is_dir()):
        # Skip community-* external store installs when auditing official repo integrity
        if sd.name.startswith("community-"):
            continue
        sk_file = sd / "SKILL.md"
        rel = f"skills/{sd.name}/SKILL.md"
        if not sk_file.exists():
            findings.append(make_finding(
                fid="SKL-001", severity="critical", category="skill", file=rel, line=1,
                rule="MISSING_SKILL_MD", message=f"Skill folder `{sd.name}` is missing `SKILL.md`.",
                suggestion="Add SKILL.md with standard YAML frontmatter.",
            ))
            continue

        text = sk_file.read_text(encoding="utf-8", errors="replace")
        approx_tokens = max(1, len(text) // 4)
        fm = _parse_fm(text)
        keys = fm.get("_keys", set())

        missing_keys = [k for k in REQUIRED_FM_KEYS if k not in keys]
        if missing_keys:
            findings.append(make_finding(
                fid="SKL-002", severity="high", category="skill", file=rel, line=1,
                rule="MISSING_FRONTMATTER_KEYS",
                message=f"`{sd.name}` SKILL.md missing frontmatter keys: {', '.join(missing_keys)}.",
                suggestion="Include name, description, triggers, tools, and priority in YAML frontmatter.",
            ))

        if fm.get("name") and fm["name"] != sd.name:
            findings.append(make_finding(
                fid="SKL-003", severity="medium", category="skill", file=rel, line=2,
                rule="SKILL_NAME_DIR_MISMATCH",
                message=f"Frontmatter name `{fm['name']}` does not match folder `{sd.name}`.",
                suggestion=f"Align frontmatter `name: {sd.name}` with directory name.",
            ))

        if approx_tokens > max_tokens:
            findings.append(make_finding(
                fid="SKL-004", severity="medium", category="skill", file=rel, line=1,
                rule="SKILL_TOKEN_BLOAT",
                message=f"`{sd.name}` is ~{approx_tokens} tokens (>{max_tokens}); violates progressive disclosure.",
                suggestion="Move bulky tables/examples into `references/` or `templates/` and link them.",
            ))

        for link in MD_LINK_RE.findall(text):
            linked_path = (sd / link).resolve()
            if not linked_path.exists():
                findings.append(make_finding(
                    fid="SKL-005", severity="high", category="skill", file=rel, line=1,
                    rule="BROKEN_RELATIVE_LINK",
                    message=f"Broken relative link `{link}` inside `{rel}`.",
                    suggestion="Create the missing reference/template file or fix the relative link.",
                ))

        if routing_text and f"`{sd.name}`" not in routing_text:
            findings.append(make_finding(
                fid="SKL-006", severity="medium", category="skill", file="orchestrator/ROUTING_INDEX.md", line=1,
                rule="SKILL_NOT_IN_ROUTING_INDEX",
                message=f"Skill `{sd.name}` is missing from `orchestrator/ROUTING_INDEX.md`.",
                suggestion=f"Add `{sd.name}` to the routing table in `orchestrator/ROUTING_INDEX.md`.",
            ))

        for trig in fm.get("triggers", []):
            trigger_owners.setdefault(trig, []).append(sd.name)

        skill_metrics.append({
            "id": sd.name,
            "lines": len(text.splitlines()),
            "approx_tokens": approx_tokens,
            "status": "ok" if (not missing_keys and approx_tokens <= max_tokens) else "warn",
        })

    # Report heavily overloaded triggers (>3 skills sharing identical trigger word)
    for trig, owners in sorted(trigger_owners.items()):
        if len(owners) > 3:
            findings.append(make_finding(
                fid="SKL-007", severity="info", category="skill", file="orchestrator/ROUTING_INDEX.md", line=1,
                rule="BROAD_TRIGGER_OVERLAP",
                message=f"Trigger `{trig}` is shared by {len(owners)} skills: {', '.join(owners)}.",
                suggestion="Use more specific domain triggers to reduce ambiguous routing.",
            ))

    return build_report(
        tool="skill_token_auditor",
        target=root,
        findings=findings,
        extra={"skills_audited": len(skill_metrics), "skills": skill_metrics},
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Audit SKILL.md frontmatter, token budgets, links, and routing")
    add_common_cli_args(p)
    p.add_argument("--max-tokens", type=int, default=1500)
    args = p.parse_args(argv)

    rep = audit_skills(args.target, max_tokens=args.max_tokens)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
AiSkillSet One-Command Automatic Updater (Local + Zero-Git GitHub Releases).

Usage:
  python update.py              # Sync/update Antigravity from current folder
  python update.py --github     # Zero-Git self-update from GitHub Releases (with auto-rollback)
  python update.py --check      # Check local & GitHub release versions without modifying files
  python update.py --dry-run    # Preview all planned actions without modifying any file
  python update.py --git-pull   # Optional: run fast-forward git pull before syncing
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hub.backend.github_engine import check_github_release, perform_self_update
from install import print_doctor_report
from installer_core import Ansi, update_installation


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="AiSkillSet Automatic Updater (Local & Zero-Git GitHub)")
    p.add_argument("--github", action="store_true", help="Zero-Git self-update from GitHub Releases (no git required)")
    p.add_argument("--dry-run", action="store_true", help="Show planned changes without modifying any file")
    p.add_argument("--check", action="store_true", help="Check version and diff only")
    p.add_argument("--git-pull", action="store_true", help="Run safe git pull --ff-only before updating")
    p.add_argument("--profile", default=None, help="Switch active skill profile during update")
    p.add_argument("--no-color", action="store_true", help="Disable ANSI colors")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    c = Ansi(enabled=False if args.no_color else None)

    if args.github:
        rel = check_github_release(REPO_ROOT)
        print(c.bold(c.cyan("\n=== AiSkillSet Zero-Git GitHub Updater ===")))
        print(f"  Yerel Sürüm  : v{rel['local_version']}")
        print(f"  GitHub Son   : v{rel['latest_version']}")
        if not rel.get("configured") or rel.get("offline"):
            print(c.yellow(f"  Durum        : {rel.get('message')}"))
            return 0 if args.check else 1
        if args.check or args.dry_run:
            status = c.green("Yeni sürüm mevcut!") if rel["update_available"] else "Güncel."
            print(f"  Durum        : {status}")
            if rel.get("changelog"):
                print(f"\n--- Sürüm Notları ---\n{rel['changelog'][:800]}\n")
            print(c.dim("Hiçbir dosya değiştirilmedi."))
            return 0
        if not rel["update_available"]:
            print(c.green("Zaten en güncel sürüm kurulu."))
            return 0
        res = perform_self_update(REPO_ROOT)
        if not res.get("ok"):
            print(c.red(f"[HATA] {res.get('error')}"))
            return 1
        print(c.green(f"Güncelleme başarılı: v{res['old_version']} -> v{res['new_version']}"))
        print(c.dim(f"Rollback yedeği: {res['rollback_snapshot']}"))
        sync_doc = (res.get("antigravity_sync") or {}).get("doctor")
        if sync_doc:
            print_doctor_report(c, sync_doc)
            return 0 if sync_doc["ok"] else 1
        return 0

    plan = update_installation(
        REPO_ROOT,
        dry_run=args.dry_run,
        check_only=args.check,
        git_pull=args.git_pull,
        profile=args.profile,
    )

    if not plan.get("ok"):
        print(c.red(f"[HATA] {plan.get('error')}"))
        return 1

    mode_tag = "DRY-RUN" if args.dry_run else ("CHECK" if args.check else "UPDATE")
    print(c.bold(c.cyan(f"\n=== AiSkillSet Updater ({mode_tag}) ===")))
    print(f"  Sürüm        : v{plan['old_version']} -> v{plan['new_version']}")
    print(f"  Mod          : {plan['mode']}")
    print(f"  Brain DB     : {plan['brain_db_path']} (korunur)")
    if plan["relocated"]:
        print(c.yellow(f"  Klasör Taşındı: {plan['old_repo_root']} -> {plan['new_repo_root']}"))
    if plan.get("git_pull_note"):
        print(f"  Git Pull     : {plan['git_pull_note']}")
    if plan["skills_added"]:
        print(c.green(f"  + Yeni Skill : {', '.join(plan['skills_added'])}"))
    if plan["skills_removed"]:
        print(c.yellow(f"  - Silinen    : {', '.join(plan['skills_removed'])}"))
    if plan["workflows_added"]:
        print(c.green(f"  + Workflow   : {', '.join(plan['workflows_added'])}"))
    if plan["workflows_removed"]:
        print(c.yellow(f"  - Workflow   : {', '.join(plan['workflows_removed'])}"))

    if args.dry_run or args.check:
        rel = check_github_release(REPO_ROOT)
        if rel.get("configured") and not rel.get("offline"):
            print(f"  GitHub Latest: v{rel['latest_version']} ({'güncelleme var!' if rel['update_available'] else 'güncel'})")
        print(c.dim("\nHiçbir dosya değiştirilmedi."))
        return 0

    if plan.get("db_backup"):
        print(c.dim(f"  DB Yedeği    : {plan['db_backup']}"))

    if plan.get("doctor"):
        print_doctor_report(c, plan["doctor"])
        return 0 if plan["doctor"]["ok"] else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())

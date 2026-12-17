#!/usr/bin/env python3
"""
Git Pre-Commit Hook Manager (`tools/git_hooks.py`).

Installs or removes a lightweight `.git/hooks/pre-commit` script in any target
Git repository that runs `secret_scanner.py` and `security_code_auditor.py`
against staged files before commit.
"""

from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK_MARKER = "# Managed by engram-hub pre-commit hook"


def install_pre_commit_hook(target_repo: str | Path, *, engram_root: Path = REPO_ROOT) -> Dict[str, Any]:
    root = Path(target_repo).expanduser().resolve()
    git_dir = root / ".git"
    if not git_dir.is_dir():
        raise ValueError(f"Not a Git repository (missing .git/): {root}")

    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_path = hooks_dir / "pre-commit"

    engram_posix = str(engram_root.resolve()).replace("\\", "/")
    py_posix = str(Path(sys.executable).resolve()).replace("\\", "/")
    script = f"""#!/usr/bin/env sh
{HOOK_MARKER}
set -e
STAGED=$(git diff --cached --name-only --diff-filter=ACM)
if [ -z "$STAGED" ]; then
  exit 0
fi
"{py_posix}" - <<'PY'
import subprocess, sys
from pathlib import Path

engram = Path(r"{engram_posix}")
sys.path.insert(0, str(engram))
from tools.secret_scanner import scan_secrets
from tools.security_code_auditor import audit_security_code

files = subprocess.check_output(["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"], text=True).splitlines()
failed = False
for rel in files:
    p = Path(rel)
    if not p.is_file():
        continue
    s_rep = scan_secrets(p)
    if s_rep["summary"]["critical"] > 0 or s_rep["summary"]["high"] > 0:
        print(f"[engram-hub] SECRET BLOCKED in {{rel}}:")
        for f in s_rep["findings"]:
            print(f"  L{{f['line']}} {{f['rule']}}: {{f['message']}}")
        failed = True
    c_rep = audit_security_code(p)
    if c_rep["summary"]["critical"] > 0:
        print(f"[engram-hub] CRITICAL SAST BLOCKED in {{rel}}:")
        for f in c_rep["findings"]:
            if f["severity"] == "critical":
                print(f"  L{{f['line']}} {{f['rule']}}: {{f['message']}}")
        failed = True
sys.exit(1 if failed else 0)
PY
"""
    hook_path.write_text(script, encoding="utf-8", newline="\n")
    try:
        st = os.stat(hook_path)
        os.chmod(hook_path, st.st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    return {"ok": True, "hook_path": str(hook_path), "action": "installed"}


def uninstall_pre_commit_hook(target_repo: str | Path) -> Dict[str, Any]:
    root = Path(target_repo).expanduser().resolve()
    hook_path = root / ".git" / "hooks" / "pre-commit"
    if not hook_path.exists():
        return {"ok": True, "action": "not_installed"}
    txt = hook_path.read_text(encoding="utf-8", errors="replace")
    if HOOK_MARKER not in txt:
        raise ValueError("Existing pre-commit hook is not managed by engram-hub; refusing to delete.")
    hook_path.unlink()
    return {"ok": True, "hook_path": str(hook_path), "action": "removed"}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Install or remove engram-hub Git pre-commit security hook")
    p.add_argument("action", choices=("install", "uninstall"))
    p.add_argument("target", nargs="?", default=".")
    args = p.parse_args(argv)
    res = install_pre_commit_hook(args.target) if args.action == "install" else uninstall_pre_commit_hook(args.target)
    print(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())

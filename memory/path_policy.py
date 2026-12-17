#!/usr/bin/env python3
"""
Centralized Filesystem Path Authorization Policy (`memory/path_policy.py`).

Shared across MCP (`memory/mcp_server.py`), REST (`hub/backend/app.py`,
`hub/backend/routes_platform.py`), and CLI tools (`tools/path_policy.py`) so every
filesystem-facing operation enforces the exact same canonical path, symlink,
sensitive-directory, and `ENGRAM_ALLOWED_ROOTS` containment policy (SEC-14).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

_SENSITIVE_DIR_NAMES = {
    ".ssh",
    ".aws",
    ".gnupg",
    ".kube",
    ".azure",
    ".gcloud",
    ".docker",
}


def validate_workspace_path(
    raw_path: str,
    *,
    must_exist: bool = True,
    allowed_roots_env: Optional[str] = None,
) -> Path:
    """
    Resolve symlinks and enforce sensitive-directory + ENGRAM_ALLOWED_ROOTS policy.
    Raises ValueError on any disallowed or non-existent (when must_exist=True) path.
    """
    if not raw_path or not isinstance(raw_path, str):
        raise ValueError("Target path must be a non-empty string.")
    if "\x00" in raw_path:
        raise ValueError("Target path contains invalid null byte.")
    if raw_path.startswith("\\\\") or raw_path.startswith("//"):
        raise ValueError("UNC network paths are blocked by PathAccessPolicy.")

    p = Path(raw_path).expanduser().resolve()
    if must_exist and not p.exists():
        raise ValueError(f"Target path does not exist: {p}")

    # 1. Block sensitive credential & OS system directories everywhere
    for part in p.parts:
        if part.lower() in _SENSITIVE_DIR_NAMES:
            raise ValueError(f"Access to sensitive directory '{part}' is blocked by PathAccessPolicy.")

    home = Path.home().resolve()
    system_blocks = [
        Path("/etc"),
        Path("/proc"),
        Path("/sys"),
        home / ".ssh",
        home / ".aws",
        home / ".agent-brain" / "secrets.json",
    ]
    if os.name == "nt":
        win_dir = os.environ.get("SystemRoot", r"C:\Windows")
        system_blocks.extend([Path(win_dir) / "System32", Path(win_dir) / "SysWOW64"])

    for blocked in system_blocks:
        try:
            b_res = blocked.resolve()
            if p == b_res or p.is_relative_to(b_res):
                raise ValueError("Access to restricted system/credential directory is blocked by PathAccessPolicy.")
        except OSError:
            continue

    # 2. Enforce ENGRAM_ALLOWED_ROOTS when configured
    allow_raw = (
        allowed_roots_env
        if allowed_roots_env is not None
        else os.environ.get("ENGRAM_ALLOWED_ROOTS", "")
    ).strip()
    if allow_raw:
        allowed = [Path(r.strip()).expanduser().resolve() for r in allow_raw.split(os.pathsep) if r.strip()]
        if allowed and not any(p == root or p.is_relative_to(root) for root in allowed):
            raise ValueError("Target path is outside ENGRAM_ALLOWED_ROOTS boundary.")

    return p

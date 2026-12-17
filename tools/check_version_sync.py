#!/usr/bin/env python3
"""
Single-Source Version & Documentation Drift Checker (`tools/check_version_sync.py`).

Verifies that `VERSION`, `README.md` (release badge & file tree),
`memory/mcp_server.py` (`SERVER_INFO["version"]`), and `tools/audit_schema.py`
(`SCHEMA_VERSION`) all agree with the canonical `VERSION` file (REL-02 / DOC-01).
"""

from __future__ import annotations

import io
import json
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import engram_cli
from memory.mcp_server import SERVER_INFO
from tools.audit_schema import SCHEMA_VERSION


def check_version_sync(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    ver = (repo_root / "VERSION").read_text(encoding="utf-8").strip()
    errors: List[str] = []

    if SERVER_INFO.get("version") != ver:
        errors.append(f"mcp_server SERVER_INFO.version={SERVER_INFO.get('version')} != VERSION={ver}")
    if SCHEMA_VERSION != ver:
        errors.append(f"audit_schema SCHEMA_VERSION={SCHEMA_VERSION} != VERSION={ver}")

    buf = io.StringIO()
    with redirect_stdout(buf):
        engram_cli.main(["--help"])
    if f"v{ver}" not in buf.getvalue():
        errors.append(f"engram_cli --help does not contain v{ver}")

    readme = (repo_root / "README.md").read_text(encoding="utf-8")
    if f"version-v{ver}" not in readme:
        errors.append(f"README.md badge does not match version-v{ver}")
    if f"Semantic version ({ver})" not in readme:
        errors.append(f"README.md file tree does not match Semantic version ({ver})")

    # Verify architecture diagram does not contain stale v1 counts
    if re.search(r"16 SKILL\.md|35 Packages|4 Bundles", readme):
        errors.append("README.md still contains stale v1.0.0 architecture counts.")

    return {"ok": len(errors) == 0, "version": ver, "errors": errors}


def main() -> int:
    res = check_version_sync()
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

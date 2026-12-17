"""engram-hub package entrypoint for pip / pipx / uvx installations."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import List, Optional


def resolve_bundle_root() -> Path:
    """Return the engram-hub root containing engram_cli.py, skills/, tools/, and hub/."""
    pkg_dir = Path(__file__).resolve().parent
    bundled = pkg_dir / "_bundle"
    if (bundled / "engram_cli.py").is_file():
        return bundled
    repo_root = pkg_dir.parent
    if (repo_root / "engram_cli.py").is_file():
        return repo_root
    raise RuntimeError("engram-hub runtime bundle not found.")


def cli_main(argv: Optional[List[str]] = None) -> int:
    root = resolve_bundle_root()
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)

    spec = importlib.util.spec_from_file_location("_engram_cli_entry", root / "engram_cli.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load engram_cli.py from {root}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return int(mod.main(argv))

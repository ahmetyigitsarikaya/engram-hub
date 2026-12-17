#!/usr/bin/env python3
"""Re-export centralized PathAccessPolicy from `memory.path_policy` (SEC-14)."""

from memory.path_policy import validate_workspace_path

__all__ = ["validate_workspace_path"]

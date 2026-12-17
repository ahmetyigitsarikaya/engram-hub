#!/usr/bin/env bash
# Thin wrapper delegating to the pure-Python interactive installer.
exec python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/install.py" "$@"

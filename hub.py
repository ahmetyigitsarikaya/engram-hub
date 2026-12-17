#!/usr/bin/env python3
"""
AiSkillSet Local Hub Launcher (`python hub.py`).

- Finds a free localhost port automatically (or honors `--port`)
- Binds STRICTLY to `127.0.0.1` (never exposed to LAN/external interfaces)
- Generates a fresh one-time cryptographic session token per run
- Serves both the FastAPI REST API and the pre-built React frontend (`hub/frontend/dist`)
  with ZERO Node.js or Git required at runtime
- Opens the default browser automatically (disable with `--no-browser`)
"""

from __future__ import annotations

import argparse
import secrets
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def find_free_port(preferred: int = 4789) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return int(s.getsockname()[1])
            except OSError:
                continue
    raise RuntimeError("Could not allocate a free localhost port.")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Launch the local AiSkillSet Hub control center")
    p.add_argument("--port", type=int, default=0, help="Port to bind on 127.0.0.1 (auto if omitted)")
    p.add_argument("--no-browser", action="store_true", help="Do not automatically open the browser")
    p.add_argument("--dev", action="store_true", help="Enable localhost Vite dev-server CORS + print session token")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        import uvicorn
    except ImportError:
        print(
            "Error: Hub backend dependencies are not installed.\n"
            "Run: python -m pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 1

    from hub.backend.app import create_app

    port = args.port if args.port > 0 else find_free_port(4789)
    session_token = secrets.token_urlsafe(32)
    app = create_app(repo_root=REPO_ROOT, session_token=session_token, dev_mode=args.dev)

    url = f"http://127.0.0.1:{port}"
    print("=" * 60)
    print(f"  AiSkillSet Hub running at : {url}")
    print("  Bind address              : 127.0.0.1 (local-only)")
    if args.dev:
        print(f"  Dev X-Hub-Token           : {session_token}")
    print("  Press Ctrl+C to stop.")
    print("=" * 60, flush=True)

    if not args.no_browser:
        def _open_when_ready() -> None:
            time.sleep(0.8)
            webbrowser.open(url)

        threading.Thread(target=_open_when_ready, daemon=True).start()

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())

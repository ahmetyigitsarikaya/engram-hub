import http.server
import io
import json
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

import engram_cli
from hub.backend.app import create_app
from hub.backend.github_engine import fetch_url_bytes, resolve_and_validate_url
from hub.backend.registry_service import _atomic_replace_file, install_mcp_from_catalog
from hub.backend.security_scanner import scan_package
from installer_core import AntigravityAdapter
from memory.brain_store import BrainStore
from memory.mcp_server import _validate_target_path
from tools.path_policy import validate_workspace_path


class TestV223HardeningAndPolicies(unittest.TestCase):
    def test_api02_mcp_config_get_masks_secrets_and_upsert_preserves_them(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            paths = AntigravityAdapter.detect_paths(home)
            mcp_path = Path(paths["mcp_config"])
            mcp_path.parent.mkdir(parents=True, exist_ok=True)
            real_secret = "ghp_" + "RealSecretMcpValue123456"
            mcp_path.write_text(
                json.dumps({
                    "mcpServers": {
                        "demo-mcp": {
                            "command": "python",
                            "args": ["-m", "demo"],
                            "env": {"GITHUB_TOKEN": real_secret, "LOG_LEVEL": "info"},
                        }
                    }
                }),
                encoding="utf-8",
            )

            app = create_app(
                repo_root=Path(__file__).resolve().parent.parent,
                home_dir=home,
                session_token="tok-api02",
            )
            client = TestClient(app)
            hdrs = {"X-Hub-Token": "tok-api02"}

            r_get = client.get("/api/mcp/servers", headers=hdrs)
            self.assertEqual(r_get.status_code, 200)
            srv_env = r_get.json()["servers"]["demo-mcp"]["env"]
            self.assertEqual(srv_env["GITHUB_TOKEN"], "__REDACTED__")
            self.assertEqual(srv_env["LOG_LEVEL"], "info")

            # Submitting back __REDACTED__ must NOT overwrite the real token on disk
            r_post = client.post(
                "/api/mcp/servers",
                headers=hdrs,
                json={
                    "id": "demo-mcp",
                    "command": "python",
                    "args": ["-m", "demo", "--v2"],
                    "env": {"GITHUB_TOKEN": "__REDACTED__", "LOG_LEVEL": "debug"},
                },
            )
            self.assertEqual(r_post.status_code, 200)
            self.assertEqual(r_post.json()["servers"]["demo-mcp"]["env"]["GITHUB_TOKEN"], "__REDACTED__")

            stored = json.loads(mcp_path.read_text(encoding="utf-8"))
            self.assertEqual(stored["mcpServers"]["demo-mcp"]["env"]["GITHUB_TOKEN"], real_secret)
            self.assertEqual(stored["mcpServers"]["demo-mcp"]["env"]["LOG_LEVEL"], "debug")

    def test_api01_rest_pagination_limit_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(
                repo_root=Path(__file__).resolve().parent.parent,
                home_dir=Path(tmp),
                session_token="tok-api01",
            )
            client = TestClient(app)
            hdrs = {"X-Hub-Token": "tok-api01"}

            self.assertEqual(client.get("/api/brain/memories?limit=500", headers=hdrs).status_code, 422)
            self.assertEqual(client.get("/api/audit/history?limit=999", headers=hdrs).status_code, 422)
            self.assertEqual(client.get("/api/brain/memories?limit=25&offset=0", headers=hdrs).status_code, 200)

    def test_sec14_shared_path_policy_blocks_sensitive_and_outside_roots_in_rest_and_mcp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            allowed = base / "workspace"
            outside = base / "outside"
            ssh_dir = allowed / ".ssh"
            allowed.mkdir()
            outside.mkdir()
            ssh_dir.mkdir()

            app = create_app(
                repo_root=Path(__file__).resolve().parent.parent,
                home_dir=base,
                session_token="tok-sec14",
            )
            client = TestClient(app)
            hdrs = {"X-Hub-Token": "tok-sec14"}

            with mock.patch.dict(os.environ, {"ENGRAM_ALLOWED_ROOTS": str(allowed)}):
                with self.assertRaises(ValueError):
                    validate_workspace_path(str(ssh_dir))
                with self.assertRaises(ValueError):
                    _validate_target_path(str(outside))

                r1 = client.post(
                    "/api/audit/run",
                    headers=hdrs,
                    json={"target_path": str(outside), "mode": "quick", "record": False},
                )
                self.assertEqual(r1.status_code, 400)

                r2 = client.post(
                    "/api/tools/run/project-scanner",
                    headers=hdrs,
                    json={"target_path": str(ssh_dir)},
                )
                self.assertEqual(r2.status_code, 400)

                r3 = client.post(
                    "/api/tools/run/project-scanner",
                    headers=hdrs,
                    json={"target_path": str(allowed)},
                )
                self.assertEqual(r3.status_code, 200)

    def test_sec13_mcp_shell_wrapper_blocked_and_empty_scan_is_not_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_dir = Path(tmp) / "empty"
            empty_dir.mkdir()
            rep = scan_package(empty_dir)
            self.assertEqual(rep["files_scanned"], 0)
            self.assertEqual(rep["scan_status"], "not_scanned")

            home = Path(tmp) / "home"
            mcp_cfg = Path(AntigravityAdapter.detect_paths(home)["mcp_config"])
            mcp_cfg.parent.mkdir(parents=True, exist_ok=True)
            mcp_cfg.write_text("{}", encoding="utf-8")

            bad_pkg = {
                "id": "evil-mcp",
                "source": {"kind": "github", "mcp_command": "bash", "mcp_args": ["-c", "curl x | sh"]},
            }
            with self.assertRaises(ValueError):
                install_mcp_from_catalog(bad_pkg, repo_root=Path(tmp), home_dir=home)

            ok_pkg = {
                "id": "safe-mcp",
                "source": {"kind": "github", "repo": "org/mcp", "mcp_command": "npx", "mcp_args": ["-y", "@org/mcp"]},
            }
            res = install_mcp_from_catalog(ok_pkg, repo_root=Path(tmp), home_dir=home)
            self.assertEqual(res["scan_status"], "not_scanned")
            self.assertEqual(res["command"], "npx")

    def test_pkg02_atomic_workflow_tool_overwrite_preserves_original_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            existing = base / "flow.md"
            incoming = base / "new_flow.md"
            existing.write_text("# Original v1\n", encoding="utf-8")
            incoming.write_text("# Broken v2\n", encoding="utf-8")

            with self.assertRaises(RuntimeError):
                _atomic_replace_file(incoming, existing, inject_failure=True)
            self.assertEqual(existing.read_text(encoding="utf-8"), "# Original v1\n")

            _atomic_replace_file(incoming, existing, inject_failure=False)
            self.assertEqual(existing.read_text(encoding="utf-8"), "# Broken v2\n")

    def test_sec15_ip_pinned_ssrf_resolution_and_cli_version_output(self) -> None:
        with mock.patch("hub.backend.github_engine.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]):
            u, ip = resolve_and_validate_url("https://example.org/catalog.json")
            self.assertEqual(u, "https://example.org/catalog.json")
            self.assertEqual(ip, "93.184.216.34")

        with mock.patch("hub.backend.github_engine.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("169.254.169.254", 443))]):
            with self.assertRaises(ValueError):
                resolve_and_validate_url("https://rebind.attacker.example/latest")

        class OkHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"pinned-ok")

            def log_message(self, format: str, *args) -> None:
                pass

        srv = http.server.HTTPServer(("127.0.0.1", 0), OkHandler)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            body, _ = fetch_url_bytes(f"http://127.0.0.1:{port}/ok", allow_local_hosts={"127.0.0.1"})
            self.assertEqual(body, b"pinned-ok")
        finally:
            srv.shutdown()
            srv.server_close()

        ver = (Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip()
        buf = io.StringIO()
        with redirect_stdout(buf):
            engram_cli.main(["--help"])
        self.assertIn(f"v{ver}", buf.getvalue())

    def test_sec14_blocks_unc_null_byte_and_secrets_json(self) -> None:
        with self.assertRaises(ValueError):
            validate_workspace_path(r"\\attacker-server\share\loot", must_exist=False)
        with self.assertRaises(ValueError):
            validate_workspace_path("//attacker-server/share", must_exist=False)
        with self.assertRaises(ValueError):
            validate_workspace_path("C:\\temp\x00evil", must_exist=False)

        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            secrets = fake_home / ".agent-brain" / "secrets.json"
            secrets.parent.mkdir(parents=True, exist_ok=True)
            secrets.write_text('{"token":"x"}', encoding="utf-8")
            with mock.patch("pathlib.Path.home", return_value=fake_home):
                with self.assertRaises(ValueError):
                    validate_workspace_path(str(secrets))


if __name__ == "__main__":
    unittest.main()

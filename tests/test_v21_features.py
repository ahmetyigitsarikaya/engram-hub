import http.server
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from hub.backend.app import create_app
from hub.backend.github_engine import check_github_release, save_hub_config
from memory.brain_store import BrainStore
from tools.audit_runner import run_audit
from tools.blueprint_manager import apply_blueprint, export_blueprint, list_blueprints
from tools.security_code_auditor import audit_security_code


class TestV21PlatformFeatures(unittest.TestCase):
    def test_inline_engram_ignore_and_project_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                "import os\n"
                "os.system('ls')  # engram-ignore: PY_OS_SYSTEM\n"
                "eval('1+1')\n",
                encoding="utf-8",
            )
            (root / "ignored_dir").mkdir()
            (root / "ignored_dir" / "legacy.py").write_text("eval('legacy')\n", encoding="utf-8")
            (root / ".engram.json").write_text(
                json.dumps({"ignore_paths": ["ignored_dir/*"], "disabled_rules": ["PY_EVAL_EXEC"]}),
                encoding="utf-8",
            )

            rep = audit_security_code(root)
            self.assertEqual(len(rep["findings"]), 0, rep)
            self.assertGreaterEqual(rep["suppressed"], 3)

    def test_hybrid_semantic_search_bilingual_concepts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = BrainStore(Path(tmp) / "brain.db")
            store.save_memory(
                project_name="ChronicleOps",
                title="HttpOnly Cookie and Double-Submit CSRF Guard",
                category="backend_module",
                tags=["cookie", "csrf", "httponly"],
                summary="Stateless HttpOnly cookie guard with double-submit CSRF token validation.",
                content="Uses PBKDF2-SHA256 hashing and sliding-window rate limits on login.",
            )
            # Zero exact keyword overlap: Turkish conceptual query -> English security module
            hits = store.search_memory("oturum güvenliği", limit=5)
            self.assertGreaterEqual(len(hits), 1)
            self.assertEqual(hits[0]["project_name"], "ChronicleOps")
            self.assertEqual(hits[0]["match_type"], "semantic")

    def test_blueprint_export_list_and_apply_with_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            src = base / "source_proj"
            dst = base / "new_proj"
            db = base / "brain.db"
            (src / "styles").mkdir(parents=True)
            (src / "styles" / "tokens.css").write_text(":root { --accent: #10b981; }\n", encoding="utf-8")
            (src / "security_utils.py").write_text(
                'API_KEY = "sk-1234567890abcdef1234567890abcdef"\n',
                encoding="utf-8",
            )

            exported = export_blueprint("ChronicleOps", src, db_path=db)
            self.assertTrue(exported["ok"])
            self.assertEqual(len(exported["files_included"]), 2)

            bps = list_blueprints(db_path=db)
            self.assertEqual(len(bps), 1)

            applied = apply_blueprint(exported["memory_id"], dst, db_path=db)
            self.assertTrue(applied["ok"])
            self.assertEqual(len(applied["applied"]), 2)
            self.assertTrue((dst / "styles" / "tokens.css").is_file())
            sec_text = (dst / "security_utils.py").read_text(encoding="utf-8")
            self.assertNotIn("sk-1234567890abcdef", sec_text)

    def test_audit_runner_git_diff_mode_and_auto_record(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "brain.db"
            subprocess.run(["git", "init"], cwd=str(root), capture_output=True, check=True)
            subprocess.run(["git", "config", "user.email", "test@local"], cwd=str(root), capture_output=True, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=str(root), capture_output=True, check=True)

            (root / "old_bad.py").write_text("eval('old')\n", encoding="utf-8")
            subprocess.run(["git", "add", "old_bad.py"], cwd=str(root), capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=str(root), capture_output=True, check=True)

            # New untracked clean file; old_bad.py is unchanged
            (root / "new_clean.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

            rep = run_audit(root, mode="quick", changed_only=True, record_db_path=db)
            self.assertEqual(rep["diff_mode"], "working-tree")
            self.assertEqual(len(rep["findings"]), 0, rep)

            hist = BrainStore(db).get_audit_history()
            self.assertEqual(len(hist), 1)
            self.assertEqual(hist[0]["score"], 100)

    def test_github_releases_404_falls_back_to_tags(self) -> None:
        class TagsOnlyHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path.endswith("/releases/latest"):
                    self.send_response(404)
                    self.end_headers()
                    return
                if "/tags" in self.path:
                    body = json.dumps([
                        {"name": "v2.0.0", "zipball_url": "http://127.0.0.1/z200.zip"},
                        {"name": "v2.1.0", "zipball_url": "http://127.0.0.1/z210.zip"},
                    ]).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def log_message(self, format: str, *args) -> None:
                pass

        srv = http.server.HTTPServer(("127.0.0.1", 0), TagsOnlyHandler)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp) / "repo"
                home = Path(tmp) / "home"
                repo.mkdir()
                (repo / "VERSION").write_text("2.0.0\n", encoding="utf-8")
                save_hub_config(repo, {"github_repo": "owner/engram-hub", "api_base": f"http://127.0.0.1:{port}"})

                info = check_github_release(repo, home_dir=home)
                self.assertFalse(info["offline"], info)
                self.assertEqual(info["source"], "tag")
                self.assertEqual(info["latest_version"], "2.1.0")
                self.assertTrue(info["update_available"])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_hub_telemetry_and_blueprints_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            db = home / ".agent-brain" / "brain.db"
            store = BrainStore(db)
            store.save_memory(project_name="Demo", title="Design Tokens", category="design_system", tags=["blueprint"])
            store.record_audit_run(
                project_name="Demo",
                target_path=str(base),
                mode="quick",
                score=92,
                summary={"critical": 0, "high": 0, "medium": 1, "low": 1, "info": 0},
                auditors_run=["secret_scanner"],
            )

            app = create_app(
                repo_root=Path(__file__).resolve().parent.parent,
                session_token="test-tok-v21",
                home_dir=home,
            )
            client = TestClient(app)
            hdrs = {"X-Hub-Token": "test-tok-v21"}
            r_tel = client.get("/api/telemetry", headers=hdrs)
            self.assertEqual(r_tel.status_code, 200)
            data = r_tel.json()
            self.assertEqual(data["total_memories"], 1)
            self.assertEqual(data["total_blueprints"], 1)
            self.assertEqual(data["average_audit_score"], 92.0)

            r_bp = client.get("/api/blueprints", headers=hdrs)
            self.assertEqual(r_bp.status_code, 200)
            self.assertEqual(len(r_bp.json()["blueprints"]), 1)


if __name__ == "__main__":
    unittest.main()

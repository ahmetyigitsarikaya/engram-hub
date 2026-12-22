import copy
import http.server
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hub.backend.app import create_app
from hub.backend.github_engine import save_hub_config
from hub.backend.registry_service import validate_catalog


def _skill_package(pid: str, raw_url: str, *, size_kb: int = 1) -> dict:
    return {
        "id": pid,
        "name": pid.replace("-", " ").title(),
        "type": "skill",
        "version": "1.0.0",
        "author": "Community Tester",
        "description": f"Test community skill {pid}.",
        "tags": ["community", "test"],
        "license": "MIT",
        "antigravity_compatible": True,
        "trust_tier": "verified_community",
        "execution_type": "prompt_only",
        "source": {
            "kind": "github",
            "repo": "acme/community-skills",
            "branch": "main",
            "subpath": f"skills/{pid}",
            "raw_url": raw_url,
        },
        "requirements": [],
        "homepage": f"https://github.com/acme/community-skills/tree/main/skills/{pid}",
        "estimated_size_kb": size_kb,
    }


class TestStoreDownloads(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fake_home = self.root / "home"
        self.fake_home.mkdir()
        self.repo = self.root / "AiSkillSet_downloads_test"
        (self.repo / "registry").mkdir(parents=True)
        (self.repo / "VERSION").write_text("2.6.1\n", encoding="utf-8")

        self.slow_started = threading.Event()
        self.slow_release = threading.Event()
        self.hits_lock = threading.Lock()
        self.hits: dict[str, int] = {}
        parent = self

        class MockRawHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):  # noqa: A002
                pass

            def do_GET(self):
                with parent.hits_lock:
                    parent.hits[self.path] = parent.hits.get(self.path, 0) + 1
                if self.path == "/raw/slow.md":
                    parent.slow_started.set()
                    parent.slow_release.wait(timeout=15)
                    self._send_md("slow")
                    return
                if self.path in ("/raw/comm-a.md", "/raw/comm-d.md"):
                    self._send_md(self.path.rsplit("/", 1)[-1].removesuffix(".md"))
                    return
                if self.path == "/raw/comm-b.md":
                    self.send_response(500)
                    self.end_headers()
                    return
                self.send_response(404)
                self.end_headers()

            def _send_md(self, name: str) -> None:
                body = (
                    f"---\nname: {name}\ndescription: Clean mock skill.\n---\n"
                    f"# {name}\n\nFollow the checklist.\n"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/markdown")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockRawHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        save_hub_config(
            self.repo,
            {
                "api_base": f"http://127.0.0.1:{self.port}",
                "raw_base": f"http://127.0.0.1:{self.port}",
            },
            home_dir=self.fake_home,
        )

        raw = lambda name: f"http://127.0.0.1:{self.port}/raw/{name}.md"  # noqa: E731
        self.catalog = {
            "schema_version": 1,
            "updated_at": "2026-12-22T17:00:00+00:00",
            "packages": [
                _skill_package("comm-a", raw("comm-a")),
                _skill_package("comm-b", raw("comm-b")),
                _skill_package("comm-c", raw("comm-c")),
                _skill_package("comm-d", raw("comm-d")),
                _skill_package("slow-skill", raw("slow")),
            ],
            "bundles": [
                {
                    "id": "bundle-test-community",
                    "name": "Test Community Bundle",
                    "type": "bundle",
                    "description": "Three mock community skills.",
                    "tags": ["community"],
                    "package_ids": ["comm-a", "comm-b", "comm-c"],
                    "trust_tier": "verified_community",
                    "estimated_size_kb": 3,
                },
                {
                    "id": "bundle-test-slow",
                    "name": "Slow Bundle",
                    "type": "bundle",
                    "description": "Slow mock skill.",
                    "tags": ["community"],
                    "package_ids": ["slow-skill"],
                    "trust_tier": "verified_community",
                    "estimated_size_kb": 1,
                },
            ],
        }
        (self.repo / "registry" / "catalog.json").write_text(
            json.dumps(self.catalog, indent=2) + "\n", encoding="utf-8"
        )

        # Pre-install comm-b to verify bundle jobs skip already-installed packages without fetching.
        (self.repo / "skills" / "comm-b").mkdir(parents=True)
        (self.repo / "skills" / "comm-b" / "SKILL.md").write_text("# Existing\n", encoding="utf-8")

        self.token = "downloads-test-token"
        self.app = create_app(repo_root=self.repo, home_dir=self.fake_home, session_token=self.token)
        self.client = TestClient(self.app)
        self.headers = {"X-Hub-Token": self.token}

    def tearDown(self) -> None:
        self.slow_release.set()
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def _status(self) -> dict:
        res = self.client.get("/api/store/downloads/status", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        return res.json()

    def _wait_terminal(self, job_id: str, timeout: float = 10.0) -> dict:
        deadline = time.time() + timeout
        while time.time() < deadline:
            status = self._status()
            last = status.get("last")
            if status.get("active") is None and last and last.get("job_id") == job_id:
                return status
            time.sleep(0.05)
        self.fail(f"Timed out waiting for download job {job_id}")

    def test_initial_status_and_community_bundle_job(self) -> None:
        initial = self._status()
        self.assertIsNone(initial["active"])
        self.assertIsNone(initial["last"])
        self.assertTrue(initial["checked_at"])

        res = self.client.post("/api/store/install/bundle/bundle-test-community", headers=self.headers)
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["mode"], "background")
        self.assertFalse(body["already_running"])
        job_id = body["job"]["job_id"]
        self.assertEqual(body["job"]["total"], 3)

        final = self._wait_terminal(job_id)["last"]
        self.assertEqual(final["status"], "completed_with_errors")
        self.assertEqual(final["total"], 3)
        self.assertEqual(final["completed"], 3)
        self.assertEqual(final["installed"], 1)
        self.assertEqual(final["skipped"], 1)
        self.assertEqual(final["failed"], 1)
        self.assertEqual(final["percent"], 100)
        self.assertEqual(final["failures_total"], 1)
        self.assertEqual(final["failures"][0]["package_id"], "comm-c")
        self.assertGreater(final["downloaded_kb"], 0)
        self.assertIsInstance(final["elapsed_seconds"], int)
        self.assertTrue(final["finished_at"])

        self.assertTrue((self.repo / "skills" / "comm-a" / "SKILL.md").exists())
        self.assertFalse((self.repo / "skills" / "comm-c").exists())
        self.assertEqual(self.hits.get("/raw/comm-a.md"), 1)
        self.assertEqual(self.hits.get("/raw/comm-c.md"), 1)
        self.assertIsNone(self.hits.get("/raw/comm-b.md"))

        staging = self.fake_home / ".agent-brain" / "staging"
        if staging.exists():
            self.assertEqual([p for p in staging.iterdir()], [])

        catalog = self.client.get("/api/store/catalog", headers=self.headers).json()
        comm_a = next(p for p in catalog["packages"] if p["id"] == "comm-a")
        self.assertTrue(comm_a["installed"])

        # Retry skips both installed skills and still isolates the failing package.
        retry = self.client.post("/api/store/install/bundle/bundle-test-community", headers=self.headers)
        self.assertEqual(retry.status_code, 200, retry.text)
        retry_final = self._wait_terminal(retry.json()["job"]["job_id"])["last"]
        self.assertEqual(retry_final["status"], "completed_with_errors")
        self.assertEqual(retry_final["installed"], 0)
        self.assertEqual(retry_final["skipped"], 2)
        self.assertEqual(retry_final["failed"], 1)
        self.assertEqual(self.hits.get("/raw/comm-a.md"), 1)
        self.assertIsNone(self.hits.get("/raw/comm-b.md"))
        self.assertEqual(self.hits.get("/raw/comm-c.md"), 2)

    def test_individual_community_skill_installs_directly_from_raw_url(self) -> None:
        res = self.client.post(
            "/api/store/install/catalog/comm-d",
            headers=self.headers,
            json={"confirm": True},
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.json()["ok"])
        self.assertTrue((self.repo / "skills" / "comm-d" / "SKILL.md").exists())
        self.assertEqual(self.hits.get("/raw/comm-d.md"), 1)

    def test_single_flight_and_live_progress(self) -> None:
        res = self.client.post("/api/store/install/bundle/bundle-test-slow", headers=self.headers)
        self.assertEqual(res.status_code, 200, res.text)
        job_id = res.json()["job"]["job_id"]
        self.assertTrue(self.slow_started.wait(timeout=5), "slow fetch never started")
        try:
            active_status = self._status()
            self.assertIsNotNone(active_status["active"])
            active = active_status["active"]
            self.assertEqual(active["job_id"], job_id)
            self.assertEqual(active["status"], "running")
            self.assertEqual(active["total"], 1)
            self.assertEqual(active["completed"], 0)

            # Same bundle is idempotent while running.
            same = self.client.post("/api/store/install/bundle/bundle-test-slow", headers=self.headers)
            self.assertEqual(same.status_code, 200)
            self.assertTrue(same.json()["already_running"])

            # A different bundle is rejected while one download is active.
            conflict = self.client.post(
                "/api/store/install/bundle/bundle-test-community", headers=self.headers
            )
            self.assertEqual(conflict.status_code, 409)
            self.assertEqual(conflict.json()["detail"]["code"], "DOWNLOAD_IN_PROGRESS")
        finally:
            self.slow_release.set()

        final = self._wait_terminal(job_id)["last"]
        self.assertEqual(final["status"], "completed")
        self.assertEqual(final["installed"], 1)
        self.assertEqual(final["failed"], 0)
        self.assertTrue((self.repo / "skills" / "slow-skill" / "SKILL.md").exists())

    def test_estimated_size_schema_validation(self) -> None:
        ok, errs = validate_catalog(self.catalog)
        self.assertTrue(ok, errs)

        bad_pkg = copy.deepcopy(self.catalog)
        bad_pkg["packages"][0]["estimated_size_kb"] = -1
        ok, errs = validate_catalog(bad_pkg)
        self.assertFalse(ok)
        self.assertTrue(any("estimated_size_kb" in e for e in errs))

        bad_bool = copy.deepcopy(self.catalog)
        bad_bool["packages"][0]["estimated_size_kb"] = True
        ok, errs = validate_catalog(bad_bool)
        self.assertFalse(ok)

        bad_bundle = copy.deepcopy(self.catalog)
        bad_bundle["bundles"][0]["estimated_size_kb"] = "big"
        ok, errs = validate_catalog(bad_bundle)
        self.assertFalse(ok)
        self.assertTrue(any("Bundle" in e and "estimated_size_kb" in e for e in errs))


if __name__ == "__main__":
    unittest.main()

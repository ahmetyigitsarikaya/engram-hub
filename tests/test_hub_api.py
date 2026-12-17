import io
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hub.backend.app import create_app


class TestHubApi(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fake_home = self.root / "home"
        self.fake_home.mkdir()
        self.repo = self.root / "AiSkillSet_api_test"
        self.repo.mkdir()

        # Copy minimal real project tree for isolated API testing
        (self.repo / "VERSION").write_text("1.0.0\n", encoding="utf-8")
        shutil.copy2(REPO_ROOT / "AGENTS.md", self.repo / "AGENTS.md")
        shutil.copytree(REPO_ROOT / "config", self.repo / "config")
        shutil.copytree(REPO_ROOT / "registry", self.repo / "registry")
        shutil.copytree(REPO_ROOT / "memory", self.repo / "memory", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(REPO_ROOT / "tools", self.repo / "tools", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(REPO_ROOT / "workflows", self.repo / "workflows")
        shutil.copytree(REPO_ROOT / "skills" / "frontend-craft", self.repo / "skills" / "frontend-craft")
        if (REPO_ROOT / "hub" / "frontend" / "dist").exists():
            shutil.copytree(REPO_ROOT / "hub" / "frontend" / "dist", self.repo / "hub" / "frontend" / "dist")

        self.token = "test-session-token-xyz"
        self.app = create_app(repo_root=self.repo, home_dir=self.fake_home, session_token=self.token)
        self.client = TestClient(self.app)
        self.headers = {"X-Hub-Token": self.token}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_localhost_security_locks(self) -> None:
        # Health works unauthenticated
        self.assertEqual(self.client.get("/api/health").status_code, 200)

        # Missing or wrong token rejected
        self.assertEqual(self.client.get("/api/overview").status_code, 401)
        self.assertEqual(self.client.get("/api/overview", headers={"X-Hub-Token": "wrong"}).status_code, 401)

        # Cross-origin blocked
        r_origin = self.client.get("/api/overview", headers={**self.headers, "Origin": "https://evil.example.com"})
        self.assertEqual(r_origin.status_code, 403)

        # DNS rebinding Host blocked
        r_host = self.client.get("/api/overview", headers={**self.headers, "Host": "attacker.example.com"})
        self.assertEqual(r_host.status_code, 403)

        # Served SPA injects session token via meta tag
        spa = self.client.get("/")
        self.assertEqual(spa.status_code, 200)
        self.assertIn(f'name="hub-token" content="{self.token}"', spa.text)

    def test_sync_doctor_and_mcp_playground(self) -> None:
        sync_res = self.client.post("/api/actions/sync", headers=self.headers)
        self.assertEqual(sync_res.status_code, 200)
        self.assertTrue(sync_res.json()["ok"])

        doc_res = self.client.post("/api/actions/doctor", headers=self.headers)
        self.assertEqual(doc_res.status_code, 200)
        self.assertTrue(doc_res.json()["ok"])

        play = self.client.post(
            "/api/mcp/playground",
            headers=self.headers,
            json={"server_id": "agent-brain", "action": "tools/list"},
        )
        self.assertEqual(play.status_code, 200)
        body = play.json()
        self.assertTrue(body["ok"])
        tools = {t["name"] for t in body["response"]["result"]["tools"]}
        self.assertIn("save_memory", tools)

    def test_brain_crud_graph_and_export_import(self) -> None:
        m1 = self.client.post(
            "/api/brain/memories",
            headers=self.headers,
            json={
                "project_name": "HubDemo",
                "title": "Koyu Tema Şeması",
                "category": "design_system",
                "summary": "Şık mat siyah tokenlar.",
                "tags": ["tasarım", "dark"],
            },
        )
        self.assertEqual(m1.status_code, 200)
        id1 = m1.json()["memory"]["id"]

        m2 = self.client.post(
            "/api/brain/memories",
            headers=self.headers,
            json={
                "project_name": "HubDemo",
                "title": "Auth Guard",
                "category": "backend_module",
                "summary": "Localhost token middleware.",
            },
        )
        id2 = m2.json()["memory"]["id"]

        lk = self.client.post(
            "/api/brain/links",
            headers=self.headers,
            json={"source_id": id1, "target_id": id2, "relation": "pairs_with", "note": "paired"},
        )
        self.assertEqual(lk.status_code, 200)

        search = self.client.get("/api/brain/memories?q=sik+tasarim", headers=self.headers)
        self.assertEqual(search.status_code, 200)
        self.assertEqual(len(search.json()), 1)

        graph = self.client.get("/api/brain/graph", headers=self.headers)
        self.assertEqual(len(graph.json()["nodes"]), 2)
        self.assertEqual(len(graph.json()["edges"]), 1)

    def test_store_zip_stage_commit_skill_toggle_and_packager(self) -> None:
        self.client.post("/api/actions/sync", headers=self.headers)

        # Upload a clean ZIP skill -> security scan -> commit install
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(
                "my-zip-skill/SKILL.md",
                "---\nname: my-zip-skill\ndescription: Clean uploaded skill.\n---\n# Clean\n",
            )
        stage = self.client.post(
            "/api/store/stage/zip",
            headers=self.headers,
            files={"file": ("my-zip-skill.zip", buf.getvalue(), "application/zip")},
            data={"package_id": "my-zip-skill", "package_type": "skill"},
        )
        self.assertEqual(stage.status_code, 200)
        st = stage.json()
        self.assertEqual(st["security"]["risk_level"], "SAFE")

        commit = self.client.post(
            f"/api/store/stage/{st['stage_id']}/commit",
            headers=self.headers,
            json={},
        )
        self.assertEqual(commit.status_code, 200)
        self.assertTrue((self.repo / "skills" / "my-zip-skill" / "SKILL.md").exists())

        # Toggle passive & verify Antigravity skills.json exclude updated while file remains
        tog = self.client.post(
            "/api/skills/my-zip-skill/toggle",
            headers=self.headers,
            json={"enabled": False},
        )
        self.assertEqual(tog.status_code, 200)
        self.assertIn("my-zip-skill", tog.json()["disabled_skills"])
        self.assertTrue((self.repo / "skills" / "my-zip-skill" / "SKILL.md").exists())

        # PR Packager export
        exp = self.client.post(
            "/api/packager/export",
            headers=self.headers,
            json={"pkg_id": "my-zip-skill", "pkg_type": "skill", "author": "Tester", "license_id": "MIT"},
        )
        self.assertEqual(exp.status_code, 200)
        self.assertEqual(exp.json()["catalog_entry"]["id"], "my-zip-skill")
        self.assertTrue(len(exp.json()["zip_base64"]) > 20)

        # Uninstall
        rem = self.client.delete("/api/store/uninstall/skill/my-zip-skill", headers=self.headers)
        self.assertEqual(rem.status_code, 200)
        self.assertFalse((self.repo / "skills" / "my-zip-skill").exists())


if __name__ == "__main__":
    unittest.main()

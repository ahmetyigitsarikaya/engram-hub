import http.server
import io
import json
import shutil
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hub.backend.github_engine import (
    check_github_release,
    perform_self_update,
    safe_extract_zip,
    save_hub_config,
    stage_package_from_url,
)
from memory.brain_store import BrainStore


def _build_zip_bytes(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc, text in files.items():
            zf.writestr(arc, text)
    return buf.getvalue()


class TestZeroGitHubEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fake_home = self.root / "home"
        self.fake_home.mkdir()
        self.repo = self.root / "AiSkillSet_mock"
        self.repo.mkdir()
        (self.repo / "VERSION").write_text("1.0.0\n", encoding="utf-8")
        (self.repo / "AGENTS.md").write_text("# Old v1.0.0\n", encoding="utf-8")
        (self.repo / "skills" / "user-custom-skill").mkdir(parents=True)
        (self.repo / "skills" / "user-custom-skill" / "SKILL.md").write_text("# Keep Me\n", encoding="utf-8")
        shutil.copytree(REPO_ROOT / "memory", self.repo / "memory", ignore=shutil.ignore_patterns("__pycache__"))

        # Prepare mock zipballs
        self.pkg_zip = _build_zip_bytes(
            {
                "owner-demo-abc123/README.md": "# Root\n",
                "owner-demo-abc123/skills/cool-skill/SKILL.md": "---\nname: cool-skill\n---\n# Cool\n",
                "owner-demo-abc123/skills/cool-skill/references/ref.md": "# Ref\n",
            }
        )
        self.release_zip = _build_zip_bytes(
            {
                "owner-AiSkillSet-v2/VERSION": "2.0.0\n",
                "owner-AiSkillSet-v2/AGENTS.md": "# Upgraded v2.0.0\n",
                "owner-AiSkillSet-v2/skills/official-new/SKILL.md": "---\nname: official-new\n---\n# New\n",
            }
        )
        self.raw_skill = b"---\nname: raw-skill\n---\n# Raw Skill\n"

        parent = self

        class MockGitHubHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):  # noqa: A002
                pass

            def do_GET(self):
                if self.path == "/repos/acme/AiSkillSet/releases/latest":
                    if self.headers.get("If-None-Match") == '"etag-v2"':
                        self.send_response(304)
                        self.end_headers()
                        return
                    body = json.dumps(
                        {
                            "tag_name": "v2.0.0",
                            "body": "## Release 2.0.0\n- Added Zero-Git Hub",
                            "zipball_url": f"http://127.0.0.1:{parent.port}/zipballs/release-v2.zip",
                            "html_url": "https://github.com/acme/AiSkillSet/releases/tag/v2.0.0",
                        }
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("ETag", '"etag-v2"')
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/zipballs/release-v2.zip":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.end_headers()
                    self.wfile.write(parent.release_zip)
                elif self.path == "/repos/owner/demo/zipball/main":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.end_headers()
                    self.wfile.write(parent.pkg_zip)
                elif self.path == "/raw/SKILL.md":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/markdown")
                    self.end_headers()
                    self.wfile.write(parent.raw_skill)
                else:
                    self.send_response(404)
                    self.end_headers()

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockGitHubHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        save_hub_config(
            self.repo,
            {
                "github_repo": "acme/AiSkillSet",
                "api_base": f"http://127.0.0.1:{self.port}",
            },
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def test_zero_git_subfolder_and_raw_download(self) -> None:
        stage_sub = self.root / "stage_sub"
        res = stage_package_from_url(
            "https://github.com/owner/demo/tree/main/skills/cool-skill",
            stage_sub,
            repo_root=self.repo,
            home_dir=self.fake_home,
        )
        self.assertIn("SKILL.md", res["files"])
        self.assertIn("references/ref.md", res["files"])
        self.assertFalse((stage_sub / "README.md").exists())

        stage_raw = self.root / "stage_raw"
        res2 = stage_package_from_url(
            f"http://127.0.0.1:{self.port}/raw/SKILL.md",
            stage_raw,
            repo_root=self.repo,
            home_dir=self.fake_home,
        )
        self.assertEqual(res2["files"], ["SKILL.md"])
        self.assertIn("# Raw Skill", (stage_raw / "SKILL.md").read_text(encoding="utf-8"))

    def test_zip_slip_path_traversal_blocked(self) -> None:
        evil_zip = self.root / "evil.zip"
        evil_zip.write_bytes(_build_zip_bytes({"../../evil.txt": "pwned"}))
        with self.assertRaises(ValueError):
            safe_extract_zip(evil_zip, self.root / "extract_here", strip_top_dir=False)

    def test_release_check_etag_self_update_and_rollback(self) -> None:
        # 1. Release check + ETag 304 cache hit
        rel1 = check_github_release(self.repo, home_dir=self.fake_home)
        self.assertTrue(rel1["update_available"])
        self.assertEqual(rel1["latest_version"], "2.0.0")
        rel2 = check_github_release(self.repo, home_dir=self.fake_home)
        self.assertTrue(rel2["from_cache"])

        # Seed brain.db to verify preservation
        brain_db = self.fake_home / ".agent-brain" / "brain.db"
        BrainStore(brain_db).save_memory(
            project_name="PreserveMe",
            title="Critical Decision",
            category="architecture",
            summary="Must survive self-update.",
        )

        # 2. Failed self-update triggers automatic rollback to v1.0.0
        failed = perform_self_update(
            self.repo,
            home_dir=self.fake_home,
            _inject_failure_after_copy=True,
        )
        self.assertFalse(failed["ok"])
        self.assertTrue(failed["rolled_back"])
        self.assertEqual((self.repo / "VERSION").read_text(encoding="utf-8").strip(), "1.0.0")
        self.assertIn("Old v1.0.0", (self.repo / "AGENTS.md").read_text(encoding="utf-8"))

        # 3. Clean self-update succeeds to v2.0.0 while keeping user custom skill & brain.db
        ok = perform_self_update(self.repo, home_dir=self.fake_home)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["new_version"], "2.0.0")
        self.assertEqual((self.repo / "VERSION").read_text(encoding="utf-8").strip(), "2.0.0")
        self.assertTrue((self.repo / "skills" / "official-new" / "SKILL.md").exists())
        self.assertTrue((self.repo / "skills" / "user-custom-skill" / "SKILL.md").exists())
        self.assertTrue(ok["db_backup"] and Path(ok["db_backup"]).exists())
        self.assertEqual(len(BrainStore(brain_db).recall_project("PreserveMe")["memories"]), 1)


if __name__ == "__main__":
    unittest.main()

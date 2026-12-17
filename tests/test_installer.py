import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from installer_core import (
    MARKER_END,
    MARKER_START,
    AntigravityAdapter,
    get_brain_dir,
    get_state_path,
    has_utf8_bom,
    install_or_reconfigure,
    load_install_state,
    read_json_safe,
    run_doctor,
    uninstall_aiskillset,
    update_installation,
)
from memory.brain_store import BrainStore


def _make_mini_repo(base: Path, version: str, skills: list[str], workflows: list[str]) -> Path:
    """Create a self-contained mini AiSkillSet repo with real memory/mcp_server.py."""
    base.mkdir(parents=True, exist_ok=True)
    (base / "VERSION").write_text(version + "\n", encoding="utf-8")
    (base / "AGENTS.md").write_text(
        f"---\ndescription: test\n---\n\n# AiSkillSet Rules v{version}\n- Rule one.\n",
        encoding="utf-8",
    )
    for sk in skills:
        d = base / "skills" / sk
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(f"---\nname: {sk}\ndescription: test skill\n---\n# {sk}\n", encoding="utf-8")
    for wf in workflows:
        d = base / "workflows"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{wf}.md").write_text(f"---\nname: {wf}\ndescription: test wf\n---\n# {wf}\n", encoding="utf-8")
    shutil.copytree(REPO_ROOT / "memory", base / "memory", ignore=shutil.ignore_patterns("__pycache__"))
    return base


class TestInstallerAndUpdaterIsolated(unittest.TestCase):
    """100% isolated tests inside a fake $HOME — never touches real ~/.gemini or ~/.agent-brain."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fake_home = self.root / "fake_home"
        self.fake_home.mkdir()
        self.paths = AntigravityAdapter.detect_paths(self.fake_home)

        # Pre-seed existing user MCP server and user GEMINI.md rules
        cfg_dir = Path(self.paths["config_dir"])
        cfg_dir.mkdir(parents=True, exist_ok=True)
        Path(self.paths["mcp_config"]).write_text(
            json.dumps(
                {
                    "mcpServers": {
                        "my-custom-mcp": {
                            "command": "node",
                            "args": ["custom.js"],
                        }
                    }
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        Path(self.paths["global_rules"]).write_text(
            "# My Personal Rules\nAlways speak concisely.\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_full_lifecycle_install_dryrun_update_relocate_doctor_uninstall(self) -> None:
        repo_v1 = _make_mini_repo(
            self.root / "AiSkillSet_v1",
            version="1.0.0",
            skills=["frontend-craft", "legacy-skill"],
            workflows=["build-project", "old-workflow"],
        )

        # 1. Fresh install in copy mode
        res = install_or_reconfigure(
            repo_v1,
            mode="copy",
            use_venv=False,
            home_dir=self.fake_home,
        )
        self.assertEqual(res["state"]["installed_version"], "1.0.0")
        self.assertTrue(get_state_path(self.fake_home).exists())

        # Verify backups were created for pre-existing mcp_config.json and GEMINI.md
        self.assertTrue(any("mcp_config.json" in b for b in res["backups"]))
        self.assertTrue(any("GEMINI.md" in b for b in res["backups"]))

        # Verify BOM-free UTF-8 JSON
        mcp_path = Path(self.paths["mcp_config"])
        self.assertFalse(has_utf8_bom(mcp_path))
        self.assertFalse(has_utf8_bom(get_state_path(self.fake_home)))

        # Verify existing user MCP server & user rules are preserved
        mcp_data = read_json_safe(mcp_path)
        self.assertIn("my-custom-mcp", mcp_data["mcpServers"])
        self.assertIn("agent-brain", mcp_data["mcpServers"])
        rules_text = Path(self.paths["global_rules"]).read_text(encoding="utf-8")
        self.assertIn("# My Personal Rules", rules_text)
        self.assertIn(MARKER_START, rules_text)
        self.assertIn("AiSkillSet Rules v1.0.0", rules_text)
        self.assertIn(MARKER_END, rules_text)

        # Save real data into brain.db to verify 100% preservation across update & uninstall
        brain_db = Path(res["state"]["brain_db_path"])
        store = BrainStore(brain_db)
        store.save_memory(
            project_name="KeepMeProject",
            title="Important User Pattern",
            category="preference",
            summary="Must survive update and uninstall untouched.",
        )

        # Doctor passes on v1
        doc1 = run_doctor(repo_v1, home_dir=self.fake_home)
        self.assertTrue(doc1["ok"], f"Doctor v1 failed: {doc1}")

        # 2. Simulate new version in a DIFFERENT directory (relocation + added/removed skills & workflows)
        repo_v2 = _make_mini_repo(
            self.root / "AiSkillSet_v2_relocated",
            version="1.1.0",
            skills=["frontend-craft", "new-skill"],
            workflows=["build-project", "new-workflow"],
        )

        # 2a. --dry-run must NOT touch any file
        mcp_before = mcp_path.read_text(encoding="utf-8")
        dry = update_installation(repo_v2, home_dir=self.fake_home, dry_run=True)
        self.assertTrue(dry["ok"])
        self.assertTrue(dry["relocated"])
        self.assertEqual(dry["skills_added"], ["new-skill"])
        self.assertEqual(dry["skills_removed"], ["legacy-skill"])
        self.assertEqual(dry["workflows_added"], ["new-workflow"])
        self.assertEqual(dry["workflows_removed"], ["old-workflow"])
        self.assertEqual(mcp_path.read_text(encoding="utf-8"), mcp_before)
        self.assertEqual(load_install_state(self.fake_home)["installed_version"], "1.0.0")
        self.assertTrue((Path(self.paths["skills_dir"]) / "legacy-skill").exists())

        # 2b. Live update from relocated folder
        upd = update_installation(repo_v2, home_dir=self.fake_home, dry_run=False)
        self.assertTrue(upd["ok"])
        self.assertTrue(upd["doctor"]["ok"], f"Doctor v2 failed: {upd['doctor']}")

        # Ghost skill/workflow cleaned up, new ones installed
        skills_dir = Path(self.paths["skills_dir"])
        self.assertFalse((skills_dir / "legacy-skill").exists())
        self.assertTrue((skills_dir / "new-skill" / "SKILL.md").exists())
        self.assertFalse((skills_dir / "old-workflow").exists())
        self.assertTrue((skills_dir / "new-workflow" / "SKILL.md").exists())

        # MCP path updated to relocated repo_v2 & user MCP preserved
        mcp_after = read_json_safe(mcp_path)
        self.assertIn("my-custom-mcp", mcp_after["mcpServers"])
        self.assertIn("AiSkillSet_v2_relocated", mcp_after["mcpServers"]["agent-brain"]["args"][0])

        # Rules block updated to v1.1.0 while keeping user rules
        rules_v2 = Path(self.paths["global_rules"]).read_text(encoding="utf-8")
        self.assertIn("# My Personal Rules", rules_v2)
        self.assertIn("AiSkillSet Rules v1.1.0", rules_v2)
        self.assertNotIn("AiSkillSet Rules v1.0.0", rules_v2)

        # Brain DB backup created and existing memory 100% intact
        self.assertTrue(upd["db_backup"] and Path(upd["db_backup"]).exists())
        self.assertEqual(len(BrainStore(brain_db).recall_project("KeepMeProject")["memories"]), 1)

        # 3. Safe Uninstall
        un = uninstall_aiskillset(repo_v2, home_dir=self.fake_home)
        self.assertTrue(un["ok"])
        self.assertFalse(get_state_path(self.fake_home).exists())
        self.assertFalse((skills_dir / "frontend-craft").exists())
        self.assertFalse((skills_dir / "new-workflow").exists())

        # User MCP server, user rules, and brain.db MUST remain intact
        mcp_un = read_json_safe(mcp_path)
        self.assertIn("my-custom-mcp", mcp_un["mcpServers"])
        self.assertNotIn("agent-brain", mcp_un["mcpServers"])

        rules_un = Path(self.paths["global_rules"]).read_text(encoding="utf-8")
        self.assertIn("# My Personal Rules", rules_un)
        self.assertNotIn(MARKER_START, rules_un)
        self.assertNotIn(MARKER_END, rules_un)

        self.assertTrue(brain_db.exists())
        self.assertEqual(len(BrainStore(brain_db).recall_project("KeepMeProject")["memories"]), 1)

    def test_register_mode_bom_free_and_relocation_cleanup(self) -> None:
        repo_v1 = _make_mini_repo(self.root / "RegV1", "1.0.0", ["frontend-craft"], ["build-project"])
        repo_v2 = _make_mini_repo(self.root / "RegV2", "1.2.0", ["frontend-craft"], ["build-project"])

        install_or_reconfigure(repo_v1, mode="register", use_venv=False, home_dir=self.fake_home)
        sj_path = Path(self.paths["skills_json"])
        self.assertFalse(has_utf8_bom(sj_path))
        sj1 = read_json_safe(sj_path)
        self.assertTrue(any("RegV1/skills" in e["path"] for e in sj1["entries"]))

        upd = update_installation(repo_v2, home_dir=self.fake_home)
        self.assertTrue(upd["ok"])
        self.assertTrue(upd["doctor"]["ok"])
        sj2 = read_json_safe(sj_path)
        self.assertFalse(any("RegV1/skills" in e["path"] for e in sj2["entries"]))
        self.assertTrue(any("RegV2/skills" in e["path"] for e in sj2["entries"]))
        self.assertFalse(has_utf8_bom(sj_path))


if __name__ == "__main__":
    unittest.main()

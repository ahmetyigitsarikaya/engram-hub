import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from installer_core import discover_profiles, install_or_reconfigure, load_install_state, update_installation
from memory.brain_store import BrainStore
from tools.git_hooks import install_pre_commit_hook, uninstall_pre_commit_hook
from tools.ide_exporter import export_for_ide
from tools.stack_recommender import recommend_stack


class TestProfilesRoutingAndPlatform(unittest.TestCase):
    def test_all_nine_profiles_exist_and_install_syncs_exclude(self) -> None:
        profiles = discover_profiles(REPO_ROOT)
        expected = {
            "fullstack-web", "systems-cpp-rust", "ai-ml-python", "cloud-go-devops",
            "mobile-desktop", "game-dev-graphics", "security-audit", "minimal-core", "all",
        }
        self.assertTrue(expected.issubset(set(profiles.keys())))

        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            fake_home.mkdir()
            res = install_or_reconfigure(REPO_ROOT, mode="register", home_dir=fake_home, profile="minimal-core")
            self.assertEqual(res["state"]["active_profile"], "minimal-core")
            self.assertGreater(len(res["state"]["disabled_skills"]), 20)

            upd = update_installation(REPO_ROOT, home_dir=fake_home, profile="all")
            self.assertTrue(upd["ok"])
            st = load_install_state(fake_home)
            self.assertEqual(st["active_profile"], "all")
            self.assertEqual(st["disabled_skills"], [])

    def test_stack_recommender_ide_exporter_hooks_and_audit_runs_migration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "rust_proj"
            proj.mkdir()
            (proj / "Cargo.toml").write_text('[package]\nname = "demo"\nversion = "0.1.0"\n', encoding="utf-8")
            (proj / "main.rs").write_text("fn main() {}\n", encoding="utf-8")
            (proj / ".git").mkdir()

            db_path = root / "brain.db"
            store = BrainStore(db_path)
            rec = recommend_stack(proj, repo_root=REPO_ROOT, db_path=db_path)
            self.assertEqual(rec["recommended_profile"], "systems-cpp-rust")
            self.assertIn("rust-systems-craft", rec["recommended_skills"])

            # audit_runs table migration & history
            run_rec = store.record_audit_run(
                project_name="rust_proj",
                target_path=str(proj),
                mode="quick",
                score=96,
                summary={"critical": 0, "high": 0, "medium": 1, "low": 0, "info": 0},
                auditors_run=["secret_scanner"],
            )
            self.assertEqual(run_rec["score"], 96)
            hist = store.get_audit_history(project_name="rust_proj")
            self.assertEqual(len(hist), 1)
            self.assertEqual(hist[0]["score"], 96)

            # Multi-IDE Exporter
            exp_cursor = export_for_ide(root / "out_cursor", ide="cursor", profile="minimal-core", repo_root=REPO_ROOT)
            self.assertTrue((root / "out_cursor" / ".cursor" / "rules" / "engram-core.mdc").exists())
            self.assertEqual(exp_cursor["skills_exported"], 7)

            exp_claude = export_for_ide(root / "out_claude", ide="claude", profile="minimal-core", repo_root=REPO_ROOT)
            self.assertTrue((root / "out_claude" / "CLAUDE.md").exists())
            self.assertEqual(exp_claude["skills_exported"], 7)

            exp_agents = export_for_ide(root / "out_agents", ide="agents", profile="minimal-core", repo_root=REPO_ROOT)
            self.assertTrue((root / "out_agents" / "AGENTS.md").exists())
            self.assertEqual(exp_agents["skills_exported"], 7)

            # Git pre-commit hook install & uninstall
            h_in = install_pre_commit_hook(proj, engram_root=REPO_ROOT)
            self.assertTrue(Path(h_in["hook_path"]).exists())
            h_out = uninstall_pre_commit_hook(proj)
            self.assertEqual(h_out["action"], "removed")
            self.assertFalse(Path(h_in["hook_path"]).exists())


if __name__ == "__main__":
    unittest.main()

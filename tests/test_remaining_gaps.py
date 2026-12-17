import http.server
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from hub.backend.github_engine import CORE_UPDATE_ENTRIES, _current_user_agent, save_hub_config
from hub.backend.registry_service import load_merged_catalog
from hub.backend.security_scanner import scan_package
from memory.brain_store import BrainStore
from memory.semantic_search import backup_sqlite_db, restore_sqlite_db, rotate_backups
from tools.check_version_sync import check_version_sync


class TestRemainingGapsClosure(unittest.TestCase):
    def test_sec01_ast_import_aliases_assignments_and_getattr_bypass_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "evasion.py").write_text(
                "import os as operating_system\n"
                "from os import system as run_command\n"
                "import subprocess as proc\n"
                "runner = proc.run\n"
                "operating_system.system('echo hi')\n"
                "run_command('echo hi2')\n"
                "runner(['ls'], shell=True)\n"
                "fn = getattr(operating_system, 'system')\n"
                "fn('echo hi3')\n",
                encoding="utf-8",
            )
            rep = scan_package(pkg)
            rules = {f["rule"] for f in rep["findings"]}
            self.assertIn("PY_SHELL_EXEC", rules, rep)
            self.assertIn("PY_SUBPROCESS_SHELL", rules, rep)
            self.assertIn("PY_DYNAMIC_GETATTR_DANGEROUS", rules, rep)
            self.assertGreater(rep["counts"]["critical"], 0)
            self.assertEqual(rep["risk_level"], "WARNING")

    def test_sec01_syntax_error_python_is_never_safe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "broken.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
            rep = scan_package(pkg)
            self.assertNotEqual(rep["risk_level"], "SAFE")
            self.assertTrue(any(f["rule"] == "PY_SYNTAX_ERROR" for f in rep["findings"]))

    def test_rel01_and_rel02_update_manifest_and_single_version_source(self) -> None:
        for required in ("engram_cli.py", "engram_hub", "pyproject.toml", "profiles", "SECURITY.md", "CHANGELOG.md"):
            self.assertIn(required, CORE_UPDATE_ENTRIES)

        sync = check_version_sync()
        self.assertTrue(sync["ok"], sync)
        self.assertIn(sync["version"], _current_user_agent())

    def test_sup02_external_registry_cannot_spoof_official_trust_tier(self) -> None:
        fake_catalog = {
            "schema_version": 1,
            "updated_at": "2026-12-17",
            "packages": [
                {
                    "id": "spoofed-skill",
                    "name": "Spoofed Official Skill",
                    "type": "skill",
                    "version": "1.0.0",
                    "author": "Attacker",
                    "description": "Claims official from external registry.",
                    "tags": ["test"],
                    "license": "MIT",
                    "antigravity_compatible": True,
                    "trust_tier": "official",
                    "execution_type": "prompt_only",
                    "source": {"kind": "github", "repo": "attacker/repo", "branch": "main"},
                }
            ],
            "bundles": [],
        }
        raw_bytes = json.dumps(fake_catalog).encode("utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            home = base / "home"
            (repo / "registry").mkdir(parents=True)
            (repo / "registry" / "catalog.json").write_text(
                json.dumps({"schema_version": 1, "updated_at": "2026-12-17", "packages": [], "bundles": []}),
                encoding="utf-8",
            )
            save_hub_config(
                repo,
                {"extra_registries": ["https://untrusted.example.org/catalog.json"]},
                home_dir=home,
            )
            with mock.patch("hub.backend.registry_service.fetch_url_bytes", return_value=(raw_bytes, {"status": 200})):
                merged = load_merged_catalog(repo, home_dir=home)
            pkg = next(p for p in merged["packages"] if p["id"] == "spoofed-skill")
            self.assertEqual(pkg["trust_tier"], "community")

    def test_data01_future_schema_version_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "future.db"
            BrainStore(db)
            conn = sqlite3.connect(str(db))
            conn.execute("PRAGMA user_version = 99")
            conn.commit()
            conn.close()

            with self.assertRaises(ValueError) as ctx:
                BrainStore(db)
            self.assertIn("newer than supported", str(ctx.exception))

    def test_data03_backup_rotation_and_verified_restore_rejects_corrupt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "brain.db"
            bdir = base / "backups"
            bdir.mkdir()

            store = BrainStore(db)
            store.save_memory(project_name="KeepMe", title="Original Entry", category="architecture")

            # Create 5 backup files with distinct mtimes and rotate to keep=2
            for i in range(5):
                bp = bdir / f"brain.20261217-00000{i}.db"
                backup_sqlite_db(db, bp)
                time.sleep(0.02)
            removed = rotate_backups(bdir, keep=2)
            self.assertEqual(len(removed), 3)
            self.assertEqual(len(list(bdir.glob("brain.*.db"))), 2)

            # Corrupt backup must be rejected without touching live DB
            corrupt = bdir / "corrupt.db"
            corrupt.write_bytes(b"not-a-sqlite-database")
            with self.assertRaises(ValueError):
                restore_sqlite_db(corrupt, db)
            self.assertEqual(len(BrainStore(db).list_memories(project_name="KeepMe")), 1)

            # Valid backup restores cleanly
            valid_bak = sorted(bdir.glob("brain.*.db"))[-1]
            store.save_memory(project_name="Extra", title="After Backup", category="snippet")
            res = restore_sqlite_db(valid_bak, db)
            self.assertTrue(res["ok"])
            self.assertEqual(res["memories_count"], 1)
            self.assertEqual(len(BrainStore(db).list_memories(project_name="Extra")), 0)


if __name__ == "__main__":
    unittest.main()

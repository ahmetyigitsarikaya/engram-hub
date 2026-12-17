import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory.brain_store import BrainStore, normalize_text


class TestBrainStore(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_brain.db"
        self.store = BrainStore(self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_turkish_english_normalization_and_fts5_search(self) -> None:
        self.assertEqual(normalize_text("Şık Tasarım Öğesi — Işık & Güvenlik"), "sik tasarim ogesi isik guvenlik")

        res = self.store.save_memory(
            project_name="FinansPanel",
            title="Şık Koyu Tema Tasarım Sistemi",
            category="design_system",
            summary="Mat grafit yüzeyler ve yüksek kontrastlı erişilebilir renk tokenları.",
            content="OLED siyah arka plan ve tek vurgu rengi.",
            code_snippet=":root { --bg-canvas: #0a0b0d; }",
            tags=["tasarım", "güvenlik", "dark-mode"],
            source_files=["src/styles/tokens.css"],
        )
        self.assertEqual(res["action"], "created")

        # Search without Turkish diacritics and with partial prefix
        hits = self.store.search_memory("sik tasarim koyu")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["project_name"], "FinansPanel")

        # Partial token match ("erisi" -> "erişilebilir")
        hits_partial = self.store.search_memory("erisi")
        self.assertEqual(len(hits_partial), 1)

        # Substring fallback inside compound token ("canvas")
        hits_sub = self.store.search_memory("canvas")
        self.assertEqual(len(hits_sub), 1)

    def test_smart_deduplication_and_upsert(self) -> None:
        r1 = self.store.save_memory(
            project_name="ShopAPI",
            title="Cursor Pagination Helper",
            category="backend_module",
            summary="Keyset pagination for PostgreSQL tables.",
            tags=["pagination"],
            source_files=["app/pagination.py"],
        )
        r2 = self.store.save_memory(
            project_name="shopapi",
            title="Cursor Pagination Helper",
            category="backend_module",
            summary="Keyset pagination for PostgreSQL tables with tie-breaker ID.",
            tags=["postgres", "performance"],
            source_files=["app/schemas.py"],
        )
        self.assertEqual(r1["action"], "created")
        self.assertEqual(r2["action"], "updated")
        self.assertTrue(r2["deduplicated"])
        self.assertEqual(r1["memory"]["id"], r2["memory"]["id"])
        self.assertIn("pagination", r2["memory"]["tags"])
        self.assertIn("postgres", r2["memory"]["tags"])
        self.assertEqual(len(self.store.list_memories()), 1)

    def test_memory_links_recall_project_and_cascade_delete(self) -> None:
        m1 = self.store.save_memory(
            project_name="PulseApp",
            title="Dark Navbar Shell",
            category="frontend_pattern",
            summary="Quiet-chrome navigation bar with keyboard shortcuts.",
            tags=["navbar", "dark-mode"],
        )["memory"]
        m2 = self.store.save_memory(
            project_name="PulseApp",
            title="Cookie Auth Flow",
            category="backend_module",
            summary="HttpOnly SameSite=Lax JWT session middleware.",
            tags=["auth", "jwt"],
        )["memory"]

        link = self.store.link_memories(m1["id"], m2["id"], relation="pairs_with", note="Navbar displays auth user state")
        self.assertEqual(link["relation"], "pairs_with")

        fetched = self.store.get_memory(m1["id"])
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched["usage_count"], 1)
        self.assertEqual(len(fetched["links"]), 1)
        self.assertEqual(fetched["links"][0]["peer_id"], m2["id"])

        recalled = self.store.recall_project("PulseApp")
        self.assertEqual(recalled["count"], 2)

        recalled_q = self.store.recall_project("PulseApp", query="navbar")
        self.assertEqual(recalled_q["count"], 1)
        self.assertEqual(recalled_q["memories"][0]["id"], m1["id"])

        # Update & Delete with cascade
        upd = self.store.update_memory(m1["id"], summary="Updated quiet-chrome navbar.")
        self.assertEqual(upd["summary"], "Updated quiet-chrome navbar.")

        self.assertTrue(self.store.delete_memory(m2["id"]))
        fetched_after = self.store.get_memory(m1["id"], increment_usage=False)
        self.assertEqual(len(fetched_after["links"]), 0)

    def test_export_import_and_cli_json(self) -> None:
        m1 = self.store.save_memory(
            project_name="Alpha",
            title="Token Ramp",
            category="design_system",
            summary="Neutral ramp.",
        )["memory"]
        m2 = self.store.save_memory(
            project_name="Alpha",
            title="Data Table",
            category="frontend_pattern",
            summary="Sortable accessible table.",
        )["memory"]
        self.store.link_memories(m2["id"], m1["id"], relation="depends_on")

        backup_path = Path(self.tmp.name) / "backup.json"
        self.store.export_json(backup_path)

        db2 = Path(self.tmp.name) / "restored.db"
        store2 = BrainStore(db2)
        imp = store2.import_json(backup_path)
        self.assertEqual(imp["created"], 2)
        self.assertEqual(imp["links_imported"], 1)

        # CLI end-to-end check
        env = os.environ.copy()
        env["BRAIN_DB_PATH"] = str(db2)
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "memory" / "memory_cli.py"), "--json", "search", "table"],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["title"], "Data Table")


if __name__ == "__main__":
    unittest.main()

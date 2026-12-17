import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory.brain_store import BrainStore
from tools.context_packer import pack_context
from tools.frontend_auditor import audit_target
from tools.pattern_extractor import extract_pattern
from tools.project_scanner import scan_project


class TestAgentTools(unittest.TestCase):
    def test_project_scanner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(
                json.dumps({"name": "demo", "dependencies": {"react": "^19.0.0", "tailwindcss": "^4.0.0"}}),
                encoding="utf-8",
            )
            (root / "requirements.txt").write_text("fastapi==0.115.0\npytest>=8.0\n", encoding="utf-8")
            (root / "main.py").write_text("print('hi')\n", encoding="utf-8")

            report = scan_project(root)
            self.assertEqual(report["total_files"], 3)
            self.assertIn("FastAPI", report["tech_stack"])
            self.assertIn("React", report["tech_stack"])
            self.assertIn("Tailwind CSS", report["tech_stack"])
            self.assertIn("main.py", report["entrypoints"])

    def test_pattern_extractor_redacts_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "auth_service.py"
            f.write_text(
                'API_KEY = "sk-supersecretkey1234567890"\n\n'
                'def verify_token(token: str) -> bool:\n'
                '    return bool(token)\n',
                encoding="utf-8",
            )
            payload = extract_pattern(f, project_name="AuthDemo")
            self.assertEqual(payload["category"], "backend_module")
            self.assertIn("verify_token", payload["symbols"])
            self.assertNotIn("sk-supersecretkey1234567890", payload["code_snippet"])
            self.assertIn("REDACTED", payload["code_snippet"])

    def test_frontend_auditor_catches_slop_and_passes_clean_ui(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "SlopHero.tsx"
            bad.write_text(
                '<div onClick={go} className="bg-gradient-to-r from-purple-500 to-indigo-500 transition-all mt-[13px]">\n'
                '  <h1>Supercharge your workflow 🚀</h1>\n'
                '  <img src="/hero.png" />\n'
                '</div>\n',
                encoding="utf-8",
            )
            bad_rep = audit_target(bad)
            rules_hit = {f["rule"] for f in bad_rep["findings"]}
            self.assertIn("AI_SLOP_PURPLE_GRADIENT", rules_hit)
            self.assertIn("MOTION_TRANSITION_ALL", rules_hit)
            self.assertIn("AI_SLOP_HYPE_COPY", rules_hit)
            self.assertIn("A11Y_CLICKABLE_DIV", rules_hit)
            self.assertIn("A11Y_IMG_MISSING_ALT", rules_hit)
            self.assertGreater(bad_rep["counts"]["critical"], 0)

            good = Path(tmp) / "CleanHero.tsx"
            good.write_text(
                '<section className="bg-[var(--bg-canvas)] p-6">\n'
                '  <h1>Track invoice cash flow</h1>\n'
                '  <button type="button" onClick={go} className="transition-colors">Create invoice</button>\n'
                '  <img src="/hero.png" alt="Monthly invoice summary" />\n'
                '</section>\n',
                encoding="utf-8",
            )
            good_rep = audit_target(good)
            self.assertEqual(good_rep["counts"]["critical"], 0)
            self.assertEqual(good_rep["score"], 100)

    def test_context_packer_auto_routes_skills_and_memories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "brain.db"
            store = BrainStore(db)
            store.save_memory(
                project_name="Krono",
                title="Graphite Dark Tokens",
                category="design_system",
                summary="Matte dark surfaces for dashboard.",
                tags=["dark-mode", "dashboard"],
            )

            bundle = pack_context(
                task="Redesign the dark mode dashboard layout and CSS tokens",
                db_path=db,
            )
            self.assertIn("frontend-craft", bundle["selected_skills"])
            self.assertEqual(len(bundle["memories_included"]), 1)
            self.assertIn("Graphite Dark Tokens", bundle["packed_markdown"])
            self.assertLessEqual(bundle["char_count"], 16050)


if __name__ == "__main__":
    unittest.main()

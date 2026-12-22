import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hub.backend.registry_service import validate_catalog
from tools.skill_token_auditor import audit_skills


class TestSkillAndWorkflowIntegrity(unittest.TestCase):
    def test_all_40_official_skills_pass_skill_token_auditor(self) -> None:
        rep = audit_skills(REPO_ROOT)
        self.assertEqual(rep["skills_audited"], 40)
        self.assertEqual(rep["summary"]["critical"], 0, f"Critical findings: {rep['findings']}")
        self.assertEqual(rep["summary"]["high"], 0, f"High findings: {rep['findings']}")
        self.assertEqual(rep["summary"]["medium"], 0, f"Medium findings: {rep['findings']}")

    def test_all_11_workflows_and_catalog_valid(self) -> None:
        workflows = sorted((REPO_ROOT / "workflows").glob("*.md"))
        self.assertEqual(len(workflows), 11)
        for wf in workflows:
            txt = wf.read_text(encoding="utf-8")
            self.assertIn("name:", txt[:300])
            self.assertIn("description:", txt[:400])

        cat = json.loads((REPO_ROOT / "registry" / "catalog.json").read_text(encoding="utf-8"))
        ok, errs = validate_catalog(cat)
        self.assertTrue(ok, f"Catalog errors: {errs}")
        self.assertEqual(len(cat["packages"]), 526)
        self.assertEqual(len(cat["bundles"]), 12)
        self.assertTrue(all(pkg.get("estimated_size_kb", 0) > 0 for pkg in cat["packages"] if pkg["type"] == "skill"))
        self.assertTrue(all(b.get("estimated_size_kb", 0) > 0 for b in cat["bundles"]))
        community = next(b for b in cat["bundles"] if b["id"] == "bundle-install-all-community")
        self.assertEqual(len(community["package_ids"]), 355)
        self.assertGreater(community["estimated_size_kb"], 3000)


if __name__ == "__main__":
    unittest.main()

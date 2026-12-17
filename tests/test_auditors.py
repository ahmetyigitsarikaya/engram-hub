import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.api_contract_auditor import audit_api_contracts
from tools.architecture_dep_auditor import audit_architecture_deps
from tools.audit_runner import run_audit
from tools.audit_schema import emit_report, format_sarif
from tools.code_quality_auditor import audit_code_quality
from tools.dependency_auditor import audit_dependencies
from tools.docker_infra_auditor import audit_docker_infra
from tools.license_compliance_auditor import audit_licenses
from tools.secret_scanner import scan_secrets
from tools.security_code_auditor import audit_security_code
from tools.seo_a11y_auditor import audit_seo_a11y
from tools.sql_schema_auditor import audit_sql_schemas


class TestMultiLanguageAuditors(unittest.TestCase):
    def test_secret_scanner_true_positive_redaction_and_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Construct synthetic AWS-style key dynamically so test file itself never trips scanners
            fake_aws = "AKIA" + "1234567890ABCDEF"
            (root / "bad.py").write_text(
                f'AWS_KEY = "{fake_aws}"\n'
                'DB_URL = "postgres://admin:S3cr3tP4ss99@db.local:5432/prod"\n',
                encoding="utf-8",
            )
            rep = scan_secrets(root)
            rules = {f["rule"] for f in rep["findings"]}
            self.assertIn("AWS_ACCESS_KEY", rules)
            self.assertIn("HARDCODED_DB_DSN", rules)
            # Verify raw secret is REDACTED in snippet
            for f in rep["findings"]:
                self.assertNotIn(fake_aws, f["snippet"])
                self.assertIn("REDACTED", f["snippet"])

            clean_dir = root / "clean"
            clean_dir.mkdir()
            (clean_dir / "ok.py").write_text("import os\nKEY = os.environ.get('API_KEY', '')\n", encoding="utf-8")
            clean_rep = scan_secrets(clean_dir)
            self.assertEqual(clean_rep["score"], 100)
            self.assertEqual(len(clean_rep["findings"]), 0)

    def test_security_code_auditor_multilang_sast(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                "import subprocess, hashlib\n"
                "def run(cmd):\n"
                "    subprocess.run(cmd, shell=True)\n"
                "    return hashlib.md5(b'x').hexdigest()\n",
                encoding="utf-8",
            )
            (root / "legacy.c").write_text('void f(char *s){ char b[8]; strcpy(b, s); }\n', encoding="utf-8")
            (root / "client.go").write_text('package main\nvar cfg = &tls.Config{InsecureSkipVerify: true}\n', encoding="utf-8")
            (root / "lib.rs").write_text("pub fn f() { unsafe { /* ptr */ } }\n", encoding="utf-8")
            (root / "view.tsx").write_text("export const X = () => <div dangerouslySetInnerHTML={{__html: a}} />;\n", encoding="utf-8")
            (root / "index.php").write_text("<?php $x = unserialize($_POST['d']); ?>\n", encoding="utf-8")

            rep = audit_security_code(root)
            rules = {f["rule"] for f in rep["findings"]}
            self.assertIn("PY_SUBPROCESS_SHELL_TRUE", rules)
            self.assertIn("WEAK_HASH_CRYPTO", rules)
            self.assertIn("CPP_UNSAFE_BUFFER_API", rules)
            self.assertIn("TLS_VERIFY_DISABLED", rules)
            self.assertIn("RUST_UNSAFE_BLOCK", rules)
            self.assertIn("XSS_UNSAFE_HTML_SINK", rules)
            self.assertIn("UNSAFE_DESERIALIZATION", rules)

            # Verify SARIF 2.1.0 validity
            sarif = format_sarif(rep)
            self.assertEqual(sarif["version"], "2.1.0")
            self.assertGreater(len(sarif["runs"][0]["results"]), 5)

    def test_sql_api_docker_seo_dep_arch_license_quality(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # SQL
            (root / "001.sql").write_text("DROP TABLE users;\nDELETE FROM sessions;\nSELECT * FROM orders;\n", encoding="utf-8")
            sql_rep = audit_sql_schemas(root)
            sql_rules = {f["rule"] for f in sql_rep["findings"]}
            self.assertIn("UNPROTECTED_DROP_OR_TRUNCATE", sql_rules)
            self.assertIn("UPDATE_OR_DELETE_WITHOUT_WHERE", sql_rules)
            self.assertIn("SELECT_STAR_QUERY", sql_rules)

            # OpenAPI
            (root / "openapi.json").write_text(
                json.dumps({"openapi": "3.1.0", "paths": {"/createUser": {"post": {"responses": {"200": {}}}}}}),
                encoding="utf-8",
            )
            api_rep = audit_api_contracts(root)
            api_rules = {f["rule"] for f in api_rep["findings"]}
            self.assertIn("MUTATING_ENDPOINT_NO_AUTH", api_rules)
            self.assertIn("MISSING_ERROR_RESPONSES", api_rules)

            # Docker
            (root / "Dockerfile").write_text("FROM python:latest\nENV API_SECRET=abc\nCMD ['python']\n", encoding="utf-8")
            doc_rep = audit_docker_infra(root)
            doc_rules = {f["rule"] for f in doc_rep["findings"]}
            self.assertIn("DOCKER_FLOATING_LATEST", doc_rules)
            self.assertIn("DOCKER_HARDCODED_SECRET_ENV", doc_rules)
            self.assertIn("DOCKER_ROOT_USER", doc_rules)

            # SEO/A11y
            (root / "index.html").write_text("<html><body><h1>Hi</h1><h3>Jump</h3><img src='a.png'></body></html>", encoding="utf-8")
            seo_rep = audit_seo_a11y(root)
            seo_rules = {f["rule"] for f in seo_rep["findings"]}
            self.assertIn("HTML_MISSING_LANG", seo_rules)
            self.assertIn("HEADING_LEVEL_SKIP", seo_rules)
            self.assertIn("IMG_MISSING_ALT", seo_rules)

            # Dependencies & License
            (root / "package.json").write_text(json.dumps({"license": "GPL-3.0", "dependencies": {"foo": "latest"}}), encoding="utf-8")
            self.assertIn("UNPINNED_NPM_VERSION", {f["rule"] for f in audit_dependencies(root)["findings"]})
            self.assertIn("DISALLOWED_LICENSE_DETECTED", {f["rule"] for f in audit_licenses(root)["findings"]})

            # Circular Python imports
            (root / "mod_a.py").write_text("import mod_b\n", encoding="utf-8")
            (root / "mod_b.py").write_text("import mod_a\n", encoding="utf-8")
            self.assertIn("CIRCULAR_DEPENDENCY", {f["rule"] for f in audit_architecture_deps(root)["findings"]})

            # Code quality
            (root / "q.py").write_text("try:\n    x = 1\nexcept:\n    pass\n", encoding="utf-8")
            self.assertIn("BARE_EMPTY_EXCEPT", {f["rule"] for f in audit_code_quality(root)["findings"]})

            # Unified audit_runner + Markdown/SARIF emit
            merged = run_audit(root, mode="full")
            self.assertEqual(merged["tool"], "audit_runner")
            self.assertIn("# audit_runner Report", emit_report(merged, "markdown"))
            self.assertEqual(json.loads(emit_report(merged, "sarif"))["version"], "2.1.0")


if __name__ == "__main__":
    unittest.main()

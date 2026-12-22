#!/usr/bin/env python3
"""
Tests for Universal Multi-IDE Sync (`tools/ide_sync.py`), Workspace Exporter
(`tools/ide_exporter.py`), and Hub Backend Multi-IDE Routes.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hub.backend.app import create_app
from tools.ide_exporter import SUPPORTED_EXPORT_IDES, export_for_ide
from tools.ide_sync import detect_ide_targets, sync_ide, sync_multiple_ides, unsync_ide


class TestMultiIdeSupport(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir(parents=True, exist_ok=True)
        self.workspace = Path(self.tmp.name) / "project"
        self.workspace.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_global_sync_and_unsync_preserves_user_data_across_all_ides(self) -> None:
        # Pre-seed user settings & custom skills in Claude, Codex, OpenCode, Cursor, Windsurf
        (self.home / ".claude" / "skills" / "my-custom-skill").mkdir(parents=True)
        (self.home / ".claude" / "skills" / "my-custom-skill" / "SKILL.md").write_text("custom", encoding="utf-8")
        (self.home / ".claude" / "CLAUDE.md").write_text("# My Personal Claude Rules\n", encoding="utf-8")
        (self.home / ".claude.json").write_text(
            json.dumps({"mcpServers": {"other-mcp": {"command": "node", "args": ["a.js"]}}}),
            encoding="utf-8",
        )

        (self.home / ".codex").mkdir(parents=True)
        (self.home / ".codex" / "config.toml").write_text('model = "o4-mini"\n', encoding="utf-8")

        (self.home / ".config" / "opencode").mkdir(parents=True)
        (self.home / ".config" / "opencode" / "opencode.json").write_text(
            json.dumps({"theme": "dark", "mcp": {"existing": {"type": "local", "command": ["echo"]}}}),
            encoding="utf-8",
        )

        (self.home / ".cursor").mkdir(parents=True)
        (self.home / ".codeium" / "windsurf").mkdir(parents=True)

        # Sync all detected IDEs
        res = sync_multiple_ides(["all"], repo_root=REPO_ROOT, home_dir=self.home, profile="backend")
        self.assertTrue(res["ok"])
        synced_ids = {item["ide"] for item in res["synced"]}
        self.assertTrue({"claude", "cursor", "codex", "opencode", "windsurf"}.issubset(synced_ids))

        # Verify Claude Code
        claude_cfg = json.loads((self.home / ".claude.json").read_text(encoding="utf-8"))
        self.assertIn("other-mcp", claude_cfg["mcpServers"])
        self.assertEqual(claude_cfg["mcpServers"]["agent-brain"]["type"], "stdio")
        claude_md = (self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("# My Personal Claude Rules", claude_md)
        self.assertIn("<!-- AISKILLSET:START -->", claude_md)
        self.assertTrue((self.home / ".claude" / "skills" / "my-custom-skill" / "SKILL.md").exists())

        # Verify OpenAI Codex TOML
        codex_toml = (self.home / ".codex" / "config.toml").read_text(encoding="utf-8")
        self.assertIn('model = "o4-mini"', codex_toml)
        self.assertIn("[mcp_servers.agent-brain]", codex_toml)

        # Verify OpenCode JSON
        oc_cfg = json.loads((self.home / ".config" / "opencode" / "opencode.json").read_text(encoding="utf-8"))
        self.assertEqual(oc_cfg["theme"], "dark")
        self.assertIn("existing", oc_cfg["mcp"])
        self.assertEqual(oc_cfg["mcp"]["agent-brain"]["type"], "local")
        self.assertTrue(oc_cfg["mcp"]["agent-brain"]["enabled"])

        # Verify Cursor & Windsurf
        cursor_mcp = json.loads((self.home / ".cursor" / "mcp.json").read_text(encoding="utf-8"))
        self.assertIn("agent-brain", cursor_mcp["mcpServers"])
        ws_mcp = json.loads((self.home / ".codeium" / "windsurf" / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertIn("agent-brain", ws_mcp["mcpServers"])

        # Verify detect_ide_targets reports all 5 as detected & synced
        detected = {t["id"]: t for t in detect_ide_targets(repo_root=REPO_ROOT, home_dir=self.home)}
        for ide in ("claude", "cursor", "codex", "opencode", "windsurf"):
            self.assertTrue(detected[ide]["detected"], ide)
            self.assertTrue(detected[ide]["synced"], ide)
            self.assertTrue(detected[ide]["mcp_configured"], ide)

        # Unsync Claude & Codex and confirm user data is untouched
        u_claude = unsync_ide("claude", home_dir=self.home)
        self.assertTrue(u_claude["ok"])
        self.assertTrue(u_claude["mcp_removed"])
        self.assertTrue(u_claude["rules_removed"])
        self.assertTrue((self.home / ".claude" / "skills" / "my-custom-skill" / "SKILL.md").exists())
        claude_cfg_after = json.loads((self.home / ".claude.json").read_text(encoding="utf-8"))
        self.assertIn("other-mcp", claude_cfg_after["mcpServers"])
        self.assertNotIn("agent-brain", claude_cfg_after["mcpServers"])

        u_codex = unsync_ide("codex", home_dir=self.home)
        self.assertTrue(u_codex["mcp_removed"])
        codex_toml_after = (self.home / ".codex" / "config.toml").read_text(encoding="utf-8")
        self.assertIn('model = "o4-mini"', codex_toml_after)
        self.assertNotIn("[mcp_servers.agent-brain]", codex_toml_after)

    def test_workspace_exporter_supports_all_7_targets(self) -> None:
        for ide in SUPPORTED_EXPORT_IDES:
            out_dir = self.workspace / ide
            res = export_for_ide(out_dir, ide=ide, profile="backend", repo_root=REPO_ROOT)
            self.assertTrue(res["ok"], ide)
            self.assertGreaterEqual(res["files_written"], 1, ide)

        self.assertTrue((self.workspace / "claude" / ".mcp.json").exists())
        self.assertTrue((self.workspace / "cursor" / ".cursor" / "mcp.json").exists())
        self.assertTrue((self.workspace / "codex" / ".codex" / "config.toml").exists())
        self.assertTrue((self.workspace / "opencode" / "opencode.json").exists())
        self.assertTrue((self.workspace / "windsurf" / ".windsurfrules").exists())
        self.assertTrue((self.workspace / "vscode" / ".vscode" / "mcp.json").exists())
        self.assertTrue((self.workspace / "agents" / "AGENTS.md").exists())

    def test_hub_api_ide_endpoints(self) -> None:
        app = create_app(repo_root=REPO_ROOT, home_dir=self.home, session_token="test-tok")
        client = TestClient(app)
        hdrs = {"X-Hub-Token": "test-tok"}

        t_resp = client.get("/api/ide/targets", headers=hdrs)
        self.assertEqual(t_resp.status_code, 200, t_resp.text)
        ids = {t["id"] for t in t_resp.json()["targets"]}
        self.assertEqual(ids, {"antigravity", "claude", "cursor", "codex", "opencode", "windsurf"})

        s_resp = client.post(
            "/api/ide/sync",
            headers=hdrs,
            json={"targets": ["opencode"], "profile": "backend"},
        )
        self.assertEqual(s_resp.status_code, 200, s_resp.text)
        self.assertEqual(s_resp.json()["count"], 1)

        u_resp = client.post("/api/ide/unsync", headers=hdrs, json={"target": "opencode"})
        self.assertEqual(u_resp.status_code, 200, u_resp.text)
        self.assertTrue(u_resp.json()["mcp_removed"])


if __name__ == "__main__":
    unittest.main()

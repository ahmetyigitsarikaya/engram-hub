import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MCP_SCRIPT = REPO_ROOT / "memory" / "mcp_server.py"


class TestMCPServerStdio(unittest.TestCase):
    """End-to-end subprocess test verifying JSON-RPC 2.0 MCP protocol and clean stdout."""

    def test_full_mcp_lifecycle_and_clean_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "mcp_test.db"
            env = os.environ.copy()
            env["BRAIN_DB_PATH"] = str(db_path)

            requests = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "test-client", "version": "1.0"},
                    },
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "save_memory",
                        "arguments": {
                            "project_name": "NovaUI",
                            "title": "OLED Siyah Tema Tokenları",
                            "category": "design_system",
                            "summary": "Saf siyah arka plan ve tek altın vurgu.",
                            "tags": ["oled", "tema", "tasarım"],
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "save_memory",
                        "arguments": {
                            "project_name": "NovaUI",
                            "title": "Accessible Modal Primitive",
                            "category": "frontend_pattern",
                            "summary": "Focus-trapped dialog with Esc handling.",
                            "tags": ["modal", "a11y"],
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {
                        "name": "link_memories",
                        "arguments": {
                            "source_id": 2,
                            "target_id": 1,
                            "relation": "depends_on",
                            "note": "Modal consumes OLED theme tokens",
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "search_memory",
                        "arguments": {"query": "siyah tasarim"},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {
                        "name": "recall_project",
                        "arguments": {"project_name": "NovaUI"},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 8,
                    "method": "tools/call",
                    "params": {
                        "name": "get_memory",
                        "arguments": {"memory_id": 2},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 9,
                    "method": "tools/call",
                    "params": {
                        "name": "update_memory",
                        "arguments": {"memory_id": 1, "summary": "Updated OLED summary"},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {
                        "name": "list_memories",
                        "arguments": {"project_name": "NovaUI"},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 11,
                    "method": "tools/call",
                    "params": {
                        "name": "delete_memory",
                        "arguments": {"memory_id": 2},
                    },
                },
            ]

            stdin_payload = ("\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n").encode("utf-8")
            env.pop("PYTHONUTF8", None)
            env.pop("PYTHONIOENCODING", None)
            proc = subprocess.run(
                [sys.executable, str(MCP_SCRIPT)],
                input=stdin_payload,
                env=env,
                capture_output=True,
                timeout=20,
                check=True,
            )
            stdout_text = proc.stdout.decode("utf-8")
            stderr_text = proc.stderr.decode("utf-8", errors="replace")

            # Verify stdout contains ONLY valid JSON-RPC frames (one per non-notification request)
            raw_lines = [ln for ln in stdout_text.splitlines() if ln.strip()]
            self.assertEqual(len(raw_lines), 11, f"Expected 11 JSON-RPC replies, got {len(raw_lines)}")
            responses = {json.loads(ln)["id"]: json.loads(ln) for ln in raw_lines}

            # 1. initialize
            self.assertEqual(responses[1]["result"]["protocolVersion"], "2025-03-26")
            self.assertEqual(responses[1]["result"]["serverInfo"]["name"], "agent-brain-mcp")

            # 2. tools/list
            tool_names = {t["name"] for t in responses[2]["result"]["tools"]}
            expected = {
                "save_memory",
                "search_memory",
                "get_memory",
                "list_memories",
                "recall_project",
                "link_memories",
                "update_memory",
                "delete_memory",
                "recommend_stack",
                "run_auditor",
                "list_skills",
                "get_skill_routing",
                "get_audit_history",
            }
            self.assertEqual(tool_names, expected)

            # 6. search_memory (TR normalized)
            search_data = json.loads(responses[6]["result"]["content"][0]["text"])
            self.assertEqual(len(search_data), 1)
            self.assertEqual(search_data[0]["title"], "OLED Siyah Tema Tokenları")

            # 7. recall_project
            recall_data = json.loads(responses[7]["result"]["content"][0]["text"])
            self.assertEqual(recall_data["count"], 2)

            # 8. get_memory includes link
            get_data = json.loads(responses[8]["result"]["content"][0]["text"])
            self.assertEqual(len(get_data["links"]), 1)

            # 9. update_memory
            upd_data = json.loads(responses[9]["result"]["content"][0]["text"])
            self.assertEqual(upd_data["summary"], "Updated OLED summary")

            # 11. delete_memory
            del_data = json.loads(responses[11]["result"]["content"][0]["text"])
            self.assertTrue(del_data["deleted"])

            # Verify logs went to stderr, not stdout
            self.assertIn("[agent-brain-mcp] Ready on stdio", stderr_text)


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path

from memory.brain_store import BrainStore
from memory.mcp_server import SUPPORTED_PROTOCOLS, handle_message
from tools.bench_memory import benchmark_scale, evaluate_golden_quality
from tools.release_attestation import generate_attestations, verify_checksums


class TestMcpConformanceEvalAndAttestation(unittest.TestCase):
    def test_mcp_conformance_all_advertised_versions_and_notifications(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = BrainStore(Path(tmp) / "mcp.db")

            for proto in SUPPORTED_PROTOCOLS:
                resp = handle_message(
                    store,
                    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": proto}},
                )
                self.assertEqual(resp["result"]["protocolVersion"], proto)
                self.assertIn("tools", resp["result"]["capabilities"])

            # Unknown version negotiates cleanly to primary advertised protocol
            fallback = handle_message(
                store,
                {"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}},
            )
            self.assertEqual(fallback["result"]["protocolVersion"], SUPPORTED_PROTOCOLS[0])

            # Ping succeeds
            ping = handle_message(store, {"jsonrpc": "2.0", "id": 3, "method": "ping"})
            self.assertEqual(ping["result"], {})

            # Notifications produce no response
            notif = handle_message(store, {"jsonrpc": "2.0", "method": "notifications/initialized"})
            self.assertIsNone(notif)

            # Unknown method returns -32601
            unk = handle_message(store, {"jsonrpc": "2.0", "id": 4, "method": "nonexistent/method"})
            self.assertEqual(unk["error"]["code"], -32601)

    def test_memory_golden_bilingual_quality_and_scale_latency(self) -> None:
        q = evaluate_golden_quality()
        self.assertGreaterEqual(q["recall_at_5"], 0.90, q)
        self.assertGreaterEqual(q["mrr"], 0.80, q)

        bench = benchmark_scale(record_count=1000)
        self.assertEqual(bench["records"], 1000)
        # Bounded fallback scan must keep p95 latency snappy even at 1k records
        self.assertLess(bench["p95_ms"], 500.0, bench)

    def test_release_attestation_generate_verify_and_tamper_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            dist.mkdir()
            (dist / "engram_hub-2.2.0-py3-none-any.whl").write_bytes(b"wheel-bytes-123")
            (dist / "engram_hub-2.2.0.tar.gz").write_bytes(b"sdist-bytes-456")

            gen = generate_attestations(dist)
            self.assertTrue(gen["ok"])
            self.assertTrue((dist / "SHA256SUMS.txt").is_file())
            self.assertTrue((dist / "sbom.json").is_file())

            ver = verify_checksums(dist)
            self.assertEqual(len(ver["verified"]), 2)

            # Tampering an artifact must fail verification
            (dist / "engram_hub-2.2.0-py3-none-any.whl").write_bytes(b"TAMPERED!")
            with self.assertRaises(ValueError):
                verify_checksums(dist)


if __name__ == "__main__":
    unittest.main()

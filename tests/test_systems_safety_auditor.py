#!/usr/bin/env python3
"""
Tests for `tools/systems_safety_auditor.py` covering Rust, C, and C++ safety
rules, test-module scoping, SAFETY comment recognition, and clean code passes.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.audit_runner import BUILTIN_AUDITORS, run_audit
from tools.systems_safety_auditor import audit_systems_safety


class TestSystemsSafetyAuditor(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_rust_detects_unsafe_ub_async_blocking_ffi_and_ignores_cfg_test(self) -> None:
        rs = self.root / "lib.rs"
        rs.write_text(
            """
use std::process::Command;

pub async fn bad_handler(user_input: &str) {
    std::thread::sleep(std::time::Duration::from_secs(1));
    let _q = format!("SELECT * FROM users WHERE name = '{}'", user_input);
    let _c = Command::new("sh").arg("-c").arg(user_input);
    let _v: i32 = "42".parse().unwrap();
    unsafe {
        let _x: u32 = std::mem::transmute(1.0f32);
    }
}

#[no_mangle]
pub extern "C" fn raw_ffi_entry(ptr: *const u8, len: usize) -> i32 {
    // SAFETY: caller guarantees ptr/len validity for test fixture
    let _s = unsafe { std::slice::from_raw_parts(ptr, len) };
    0
}

#[cfg(test)]
mod tests {
    #[test]
    fn allowed_unwrap_in_tests() {
        let n: i32 = "7".parse().unwrap();
        assert_eq!(n, 7);
    }
}
""",
            encoding="utf-8",
        )

        rep = audit_systems_safety(self.root)
        rules = {f["rule"] for f in rep["findings"]}
        self.assertIn("RUST_UNSAFE_NO_SAFETY_PROOF", rules)
        self.assertIn("RUST_TRANSMUTE_UB", rules)
        self.assertIn("RUST_UNINIT_OR_RAW_SLICE", rules)
        self.assertIn("RUST_PRODUCTION_PANIC", rules)
        self.assertIn("RUST_ASYNC_BLOCKING_CALL", rules)
        self.assertIn("RUST_FFI_UNWIND_UB", rules)
        self.assertIn("RUST_COMMAND_SHELL_INJECTION", rules)
        self.assertIn("RUST_SQL_FORMAT_INJECTION", rules)

        # Ensure only 1 production panic (not the one inside #[cfg(test)])
        panic_findings = [f for f in rep["findings"] if f["rule"] == "RUST_PRODUCTION_PANIC"]
        self.assertEqual(len(panic_findings), 1)
        self.assertEqual(panic_findings[0]["line"], 8)

    def test_c_and_cpp_detect_buffer_format_realloc_raii_and_clean_passes(self) -> None:
        c_file = self.root / "vuln.c"
        c_file.write_text(
            """
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void bad_c(char *user_input) {
    char buf[32];
    strcpy(buf, user_input);
    printf(user_input);
    system(user_input);
    char *p = malloc(16);
    p = realloc(p, 64);
    int r = rand();
    (void)r;
}
""",
            encoding="utf-8",
        )
        cpp_file = self.root / "vuln.cpp"
        cpp_file.write_text(
            """
int* bad_cpp(void* raw) {
    int* p = new int(5);
    auto* x = reinterpret_cast<int*>(raw);
    return x ? x : p;
}
""",
            encoding="utf-8",
        )

        rep = audit_systems_safety(self.root)
        rules = {f["rule"] for f in rep["findings"]}
        self.assertIn("C_UNSAFE_BUFFER_API", rules)
        self.assertIn("C_FORMAT_STRING_VULN", rules)
        self.assertIn("C_COMMAND_INJECTION_SINK", rules)
        self.assertIn("C_REALLOC_DIRECT_ASSIGN", rules)
        self.assertIn("C_WEAK_PRNG", rules)
        self.assertIn("CPP_RAW_NEW_DELETE", rules)
        self.assertIn("CPP_REINTERPRET_CAST", rules)

        # Clean Rust & C++ directory scores 100/100
        clean_dir = self.root / "clean_proj"
        clean_dir.mkdir()
        (clean_dir / "safe.rs").write_text(
            """
pub fn add(a: i32, b: i32) -> Option<i32> {
    a.checked_add(b)
}
""",
            encoding="utf-8",
        )
        clean_rep = audit_systems_safety(clean_dir)
        self.assertEqual(clean_rep["score"], 100)
        self.assertEqual(clean_rep["findings"], [])

        # Registered in audit_runner
        self.assertIn("systems_safety_auditor", BUILTIN_AUDITORS)
        runner_rep = run_audit(clean_dir, mode="only", only=["systems_safety_auditor"], run_external=False)
        self.assertEqual(runner_rep["score"], 100)


if __name__ == "__main__":
    unittest.main()

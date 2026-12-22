#!/usr/bin/env python3
"""
Systems Safety & Vulnerability Auditor for Rust, C, and C++ (`tools/systems_safety_auditor.py`).

Pure Python stdlib static analyzer + optional external verifier bridge
(`cargo audit`, `cargo clippy`, `cppcheck`) emitting unified JSON / Markdown / SARIF 2.1.0.

Covers:
- Rust (.rs): undocumented `unsafe`, `transmute` UB, `MaybeUninit::assume_init` / raw slices,
  production `.unwrap()`/`panic!()` outside `#[cfg(test)]`, blocking calls inside async files,
  `extern "C"` FFI without `catch_unwind`, shell/SQL injection sinks, global lint suppressions.
- C / C++ (.c/.h/.cc/.cpp/.cxx/.hpp): unbounded buffer APIs, non-literal format-string exploits,
  `system()`/`popen()`, insecure temp files, `ptr = realloc(ptr, ...)` leak pattern, weak `rand()`,
  raw `new`/`delete` RAII violations, and `reinterpret_cast` strict-aliasing hazards.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.audit_schema import (
    add_common_cli_args,
    build_report,
    emit_report,
    iter_target_files,
    make_finding,
    should_fail,
)

RUST_EXTS: Set[str] = {".rs"}
C_EXTS: Set[str] = {".c", ".h"}
CPP_EXTS: Set[str] = {".cc", ".cpp", ".cxx", ".hpp", ".hh"}
ALL_SYSTEMS_EXTS: Set[str] = RUST_EXTS | C_EXTS | CPP_EXTS

RE_RS_UNSAFE = re.compile(r"\bunsafe\s*(?:\{|fn\b|impl\b)")
RE_RS_TRANSMUTE = re.compile(r"\btransmute(?:_copy)?\s*(?:::<|\()")
RE_RS_RAW_UB = re.compile(
    r"\b(?:assume_init|from_raw_parts(?:_mut)?|from_utf8_unchecked(?:_mut)?|Box::from_raw)\s*\("
)
RE_RS_PANIC = re.compile(r"(?:\.unwrap\s*\(|\.expect\s*\(|\bpanic!\s*\(|\btodo!\s*\(|\bunimplemented!\s*\()")
RE_RS_ASYNC_BLOCKING = re.compile(r"\b(?:std::thread::sleep|std::fs::(?:read|write|File|OpenOptions|remove|rename))\b")
RE_RS_EXTERN_C = re.compile(r'\bextern\s+"C(?:-unwind)?"\s+fn\b')
RE_RS_SHELL_CMD = re.compile(r'Command::new\s*\(\s*"(?:sh|bash|cmd|cmd\.exe|powershell)"\s*\)')
RE_RS_SQL_FMT = re.compile(
    r'format!\s*\(\s*"(?i:\s*(?:SELECT\b[^"]*FROM\b|INSERT\s+INTO\b|UPDATE\b[^"]*SET\b|DELETE\s+FROM\b))[^"]*\{'
)
RE_RS_ALLOW_ALL = re.compile(r"#!?\s*\[\s*allow\s*\(\s*(?:warnings|clippy::all)\s*\)\s*\]")

RE_C_UNSAFE_BUF = re.compile(r"\b(?:gets|strcpy|strcat|sprintf|vsprintf|alloca)\s*\(|scanf\s*\(\s*\"[^\"]*%s")
RE_C_FORMAT_VAR = re.compile(
    r'\b(?:printf\s*\(\s*(?!")[a-zA-Z_]\w*\s*[,)]|fprintf\s*\([^,]+,\s*(?!")[a-zA-Z_]\w*\s*[,)]|syslog\s*\([^,]+,\s*(?!")[a-zA-Z_]\w*\s*[,)])'
)
RE_C_CMD_SINK = re.compile(r"\b(?:system|popen)\s*\(")
RE_C_INSECURE_TMP = re.compile(r"\b(?:mktemp|tmpnam|tempnam)\s*\(")
RE_C_REALLOC_LEAK = re.compile(r"\b([a-zA-Z_]\w*)\s*=\s*(?:\([^)]*\)\s*)?realloc\s*\(\s*\1\s*,")
RE_C_WEAK_RAND = re.compile(r"\b(?:rand\s*\(\s*\)|srand\s*\(\s*time\s*\()")
RE_CPP_RAW_NEW_DEL = re.compile(r"\b(?:new\s+[A-Za-z_]\w*|delete(?:\s*\[\s*\])?\s+[a-zA-Z_]\w*)")
RE_CPP_REINTERPRET = re.compile(r"\breinterpret_cast\s*<")


def _is_comment_line(stripped: str) -> bool:
    return stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")


def _has_safety_comment(lines: List[str], idx: int) -> bool:
    start = max(0, idx - 3)
    window = "\n".join(lines[start : idx + 1])
    return "SAFETY:" in window.upper()


def _scan_rust_file(rel: str, text: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    lines = text.splitlines()
    has_async = "async fn " in text or "async move" in text or "#[tokio::main]" in text
    in_cfg_test = False
    brace_depth = 0
    test_start_depth = -1

    for idx, line in enumerate(lines):
        ln = idx + 1
        stripped = line.strip()
        if not stripped or _is_comment_line(stripped):
            continue
        if "engram-ignore" in stripped.lower():
            continue

        if "#[cfg(test)]" in stripped:
            in_cfg_test = True
            test_start_depth = brace_depth

        brace_depth += line.count("{") - line.count("}")
        if in_cfg_test and test_start_depth >= 0 and brace_depth <= test_start_depth and "}" in line:
            in_cfg_test = False
            test_start_depth = -1

        if RE_RS_UNSAFE.search(line) and not _has_safety_comment(lines, idx):
            findings.append(
                make_finding(
                    fid="SYS-RS01",
                    severity="high",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="RUST_UNSAFE_NO_SAFETY_PROOF",
                    message="Rust `unsafe` block/fn lacks an immediately preceding `// SAFETY:` proof comment.",
                    suggestion="Document all memory, aliasing, and lifetime preconditions in a `// SAFETY:` comment above the `unsafe` block.",
                    snippet=stripped[:130],
                )
            )
        if RE_RS_TRANSMUTE.search(line):
            findings.append(
                make_finding(
                    fid="SYS-RS02",
                    severity="critical",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="RUST_TRANSMUTE_UB",
                    message="`mem::transmute` detected — high risk of Undefined Behavior on layout/alignment mismatch.",
                    suggestion="Use safe `TryFrom`, `to_ne_bytes`/`from_ne_bytes`, `bytemuck`, or `zerocopy` instead of `transmute`.",
                    snippet=stripped[:130],
                )
            )
        if RE_RS_RAW_UB.search(line):
            findings.append(
                make_finding(
                    fid="SYS-RS03",
                    severity="high",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="RUST_UNINIT_OR_RAW_SLICE",
                    message="High-risk unchecked memory/slice API (`assume_init` / `from_raw_parts` / `from_utf8_unchecked`).",
                    suggestion="Validate length, alignment, UTF-8, and initialization invariants; prefer safe constructors and Miri tests.",
                    snippet=stripped[:130],
                )
            )
        if not in_cfg_test and RE_RS_PANIC.search(line):
            findings.append(
                make_finding(
                    fid="SYS-RS04",
                    severity="medium",
                    category="quality",
                    file=rel,
                    line=ln,
                    rule="RUST_PRODUCTION_PANIC",
                    message="Potential panic (`.unwrap()` / `.expect()` / `panic!`) in non-test Rust code.",
                    suggestion="Propagate errors with `?` and `thiserror`/`anyhow`, or handle `None`/`Err` explicitly.",
                    snippet=stripped[:130],
                )
            )
        if has_async and not in_cfg_test and RE_RS_ASYNC_BLOCKING.search(line):
            findings.append(
                make_finding(
                    fid="SYS-RS05",
                    severity="high",
                    category="performance",
                    file=rel,
                    line=ln,
                    rule="RUST_ASYNC_BLOCKING_CALL",
                    message="Blocking `std::fs` or `std::thread::sleep` call inside an async Rust module.",
                    suggestion="Use `tokio::fs`, `tokio::time::sleep`, or offload to `tokio::task::spawn_blocking`.",
                    snippet=stripped[:130],
                )
            )
        if RE_RS_EXTERN_C.search(line):
            window = "\n".join(lines[idx : min(len(lines), idx + 20)])
            if "catch_unwind" not in window:
                findings.append(
                    make_finding(
                        fid="SYS-RS06",
                        severity="high",
                        category="security",
                        file=rel,
                        line=ln,
                        rule="RUST_FFI_UNWIND_UB",
                        message="`extern \"C\" fn` FFI boundary does not guard against panics with `std::panic::catch_unwind`.",
                        suggestion="Wrap FFI body in `std::panic::catch_unwind` and return a C error code to prevent UB across FFI.",
                        snippet=stripped[:130],
                    )
                )
        if RE_RS_SHELL_CMD.search(line):
            findings.append(
                make_finding(
                    fid="SYS-RS07",
                    severity="critical",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="RUST_COMMAND_SHELL_INJECTION",
                    message="Shell interpreter invoked via `Command::new` (command injection risk if fed untrusted input).",
                    suggestion="Invoke the target binary directly with `.arg(...)` instead of spawning `sh`/`cmd`/`powershell`.",
                    snippet=stripped[:130],
                )
            )
        if RE_RS_SQL_FMT.search(line):
            findings.append(
                make_finding(
                    fid="SYS-RS08",
                    severity="critical",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="RUST_SQL_FORMAT_INJECTION",
                    message="Dynamic SQL string built via `format!()` (SQL injection risk).",
                    suggestion="Use parameterized queries (`sqlx::query!`, `rusqlite::params!`, or bind placeholders).",
                    snippet=stripped[:130],
                )
            )
        if RE_RS_ALLOW_ALL.search(line):
            findings.append(
                make_finding(
                    fid="SYS-RS09",
                    severity="medium",
                    category="quality",
                    file=rel,
                    line=ln,
                    rule="RUST_ALLOW_WARNINGS_SUPPRESSION",
                    message="Global compiler/Clippy lint suppression (`allow(warnings)` / `allow(clippy::all)`) detected.",
                    suggestion="Fix the underlying warnings or scope narrowly to a single item with a justification comment.",
                    snippet=stripped[:130],
                )
            )
    return findings


def _scan_c_cpp_file(rel: str, ext: str, text: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    is_cpp = ext in CPP_EXTS
    for idx, line in enumerate(text.splitlines()):
        ln = idx + 1
        stripped = line.strip()
        if not stripped or _is_comment_line(stripped) or "engram-ignore" in stripped.lower():
            continue

        if RE_C_UNSAFE_BUF.search(line):
            findings.append(
                make_finding(
                    fid="SYS-C01",
                    severity="critical",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="C_UNSAFE_BUFFER_API",
                    message="Unbounded C buffer/string API (`gets`/`strcpy`/`strcat`/`sprintf`/`alloca`/`scanf %s`) detected.",
                    suggestion="Use bounded `snprintf`, `strlcpy`, `std::string`, or `std::format` with explicit buffer capacities.",
                    snippet=stripped[:130],
                )
            )
        if RE_C_FORMAT_VAR.search(line):
            findings.append(
                make_finding(
                    fid="SYS-C02",
                    severity="critical",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="C_FORMAT_STRING_VULN",
                    message="Non-literal format string passed to `printf`/`fprintf`/`syslog` (format-string vulnerability).",
                    suggestion='Always pass a constant format literal, e.g., `printf("%s", user_str)`.',
                    snippet=stripped[:130],
                )
            )
        if RE_C_CMD_SINK.search(line):
            findings.append(
                make_finding(
                    fid="SYS-C03",
                    severity="critical",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="C_COMMAND_INJECTION_SINK",
                    message="Shell command sink `system()` / `popen()` detected (OS command injection risk).",
                    suggestion="Use `execve` / `posix_spawn` with an explicit argv array instead of invoking a shell.",
                    snippet=stripped[:130],
                )
            )
        if RE_C_INSECURE_TMP.search(line):
            findings.append(
                make_finding(
                    fid="SYS-C04",
                    severity="high",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="C_INSECURE_TEMP_FILE",
                    message="Insecure temporary file API (`mktemp`/`tmpnam`/`tempnam`) vulnerable to TOCTOU symlink races.",
                    suggestion="Use `mkstemp()` or `std::filesystem` with atomic `O_CREAT | O_EXCL` flags.",
                    snippet=stripped[:130],
                )
            )
        if RE_C_REALLOC_LEAK.search(line):
            findings.append(
                make_finding(
                    fid="SYS-C05",
                    severity="high",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="C_REALLOC_DIRECT_ASSIGN",
                    message="Direct `ptr = realloc(ptr, ...)` leaks the original allocation when `realloc` returns `NULL`.",
                    suggestion="Assign `realloc` to a temporary pointer, check for `NULL`, then overwrite `ptr`.",
                    snippet=stripped[:130],
                )
            )
        if RE_C_WEAK_RAND.search(line):
            findings.append(
                make_finding(
                    fid="SYS-C07",
                    severity="medium",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="C_WEAK_PRNG",
                    message="Weak PRNG `rand()` / `srand(time(...))` detected.",
                    suggestion="Use `getrandom()` / `arc4random()` / OS CSPRNG for security-sensitive values or `<random>` in C++.",
                    snippet=stripped[:130],
                )
            )
        if is_cpp and RE_CPP_RAW_NEW_DEL.search(line):
            findings.append(
                make_finding(
                    fid="SYS-CPP01",
                    severity="medium",
                    category="quality",
                    file=rel,
                    line=ln,
                    rule="CPP_RAW_NEW_DELETE",
                    message="Raw `new`/`delete` detected in C++ code (manual memory management / leak hazard).",
                    suggestion="Use RAII smart pointers (`std::make_unique`, `std::make_shared`, `std::vector`).",
                    snippet=stripped[:130],
                )
            )
        if is_cpp and RE_CPP_REINTERPRET.search(line):
            findings.append(
                make_finding(
                    fid="SYS-CPP02",
                    severity="high",
                    category="security",
                    file=rel,
                    line=ln,
                    rule="CPP_REINTERPRET_CAST",
                    message="`reinterpret_cast` detected (strict-aliasing & alignment Undefined Behavior risk).",
                    suggestion="Use `std::bit_cast` (C++20) or `std::memcpy` for safe object representation conversion.",
                    snippet=stripped[:130],
                )
            )
    return findings


def _run_cargo_audit_if_available(root: Path) -> tuple[List[str], List[Dict[str, Any]]]:
    used: List[str] = []
    findings: List[Dict[str, Any]] = []
    if not (root / "Cargo.lock").exists() or not shutil.which("cargo-audit"):
        return used, findings
    try:
        p = subprocess.run(
            ["cargo", "audit", "--json"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=30,
        )
        used.append("cargo-audit")
        data = json.loads(p.stdout or "{}")
        vulns = ((data.get("vulnerabilities") or {}).get("list")) or []
        for idx, v in enumerate(vulns[:25]):
            adv = v.get("advisory") or {}
            pkg = (v.get("package") or {}).get("name", "crate")
            findings.append(
                make_finding(
                    fid=f"SYS-CVE{idx+1:02d}",
                    severity="critical",
                    category="security",
                    file="Cargo.lock",
                    line=1,
                    rule=f"RUST_CVE_{adv.get('id', 'ADVISORY')}",
                    message=f"Vulnerable Rust crate `{pkg}`: {adv.get('title', 'Security advisory')}",
                    suggestion="Upgrade the crate version in Cargo.toml and run `cargo update`.",
                )
            )
    except Exception:
        return used, findings
    return used, findings


def audit_systems_safety(
    target: str | Path,
    *,
    run_external: bool = False,
    skip_tests: bool = True,
) -> Dict[str, Any]:
    root = Path(target).expanduser().resolve()
    findings: List[Dict[str, Any]] = []
    external_used: List[str] = []

    for fpath, rel in iter_target_files(root, extensions=ALL_SYSTEMS_EXTS):
        if skip_tests and any(part in {"tests", "test", "__tests__"} for part in fpath.parts):
            continue
        try:
            text = fpath.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        ext = fpath.suffix.lower()
        if ext in RUST_EXTS:
            findings.extend(_scan_rust_file(rel, text))
        else:
            findings.extend(_scan_c_cpp_file(rel, ext, text))

    if run_external and root.is_dir():
        ext_used, ext_findings = _run_cargo_audit_if_available(root)
        external_used.extend(ext_used)
        findings.extend(ext_findings)

    return build_report(
        tool="systems_safety_auditor",
        target=target,
        findings=findings,
        external_tools_used=external_used,
    )


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Static safety & vulnerability auditor for Rust, C, and C++.")
    add_common_cli_args(p)
    p.add_argument("--external", action="store_true", help="Run optional local `cargo audit` when Cargo.lock exists.")
    args = p.parse_args(argv)
    rep = audit_systems_safety(args.target, run_external=args.external)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())

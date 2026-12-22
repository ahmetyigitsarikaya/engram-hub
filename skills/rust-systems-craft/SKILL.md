---
name: rust-systems-craft
description: >-
  Design memory-safe, zero-cost Rust systems with clean ownership/lifetime
  boundaries, documented unsafe/Miri invariants, FFI catch_unwind safety,
  non-blocking Tokio async patterns, cargo-audit/clippy/fuzz verification,
  and thiserror/anyhow error hierarchies.
triggers:
  - rust
  - cargo
  - tokio
  - ownership
  - lifetime
  - unsafe
  - clippy
  - miri
  - cargo-audit
  - ffi
  - thiserror
tools:
  - tools/systems_safety_auditor.py
  - tools/security_code_auditor.py
  - tools/architecture_dep_auditor.py
  - memory:search_memory
priority: high
---

# Rust Systems Craft & Safety Verification

Make illegal states unrepresentable via the type system, keep `unsafe` tiny and Miri-verified, enforce zero-panic production paths, and audit crates & FFI boundaries continuously.

## 1. Ownership, Borrowing & Zero-Panic Error Architecture
- **Borrow Before Cloning**: Accept `&str`, `&[T]`, or `impl AsRef<Path>` on read-only APIs; clone only when ownership transfer is genuinely required.
- **Library vs Application Errors**: Use `thiserror` typed error enums in library crates so callers can match variants; use `anyhow` (or `eyre`) with `.context("...")` at application/CLI boundaries.
- **Zero Production Panics**: Replace `.unwrap()`, `.expect()`, `panic!()`, `todo!()`, and `unimplemented!()` on fallible runtime paths with `?`, `ok_or_else`, or `checked_*` / `saturating_*` arithmetic. Restrict `.unwrap()` strictly to `#[cfg(test)]` modules.

## 2. `unsafe` Proof Protocol, FFI & Tokio Async Hygiene
- **Mandatory `// SAFETY:` Proof**: Every `unsafe { ... }` block, `unsafe fn`, or `unsafe impl` MUST be immediately preceded by a `// SAFETY:` comment proving every precondition (alignment, non-null, aliasing, lifetime, initialized bytes).
- **Avoid UB Magnets**: Never reach for `std::mem::transmute`, `transmute_copy`, or `MaybeUninit::assume_init` when safe `bytemuck`, `zerocopy`, or `TryFrom` alternatives exist.
- **FFI `catch_unwind` Mandate**: Unwinding across `extern "C"` is immediate Undefined Behavior. Wrap every `extern "C"` Rust entry point in `std::panic::catch_unwind` and return an explicit error code.
- **Never Block Tokio Workers**: Never call `std::fs`, `std::thread::sleep`, heavy CPU loops, or hold `std::sync::MutexGuard` across `.await` inside async tasks. Use `tokio::task::spawn_blocking`, `tokio::time::sleep`, and bounded `tokio::sync::mpsc::channel(cap)`.
- **Security Sinks**: Avoid shell interpolation (`Command::new("sh").arg("-c")`), dynamic SQL (`format!("SELECT ...")`), and weak PRNGs (`SmallRng` with fixed seed for tokens).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** sprinkle `.clone()` everywhere to fight the borrow checker without examining data ownership.
- **NEVER** hold a `std::sync::MutexGuard` across an `.await` point (deadlock hazard).
- **NEVER** add `unsafe` blocks without a `// SAFETY:` proof and unit/Miri test coverage.
- **NEVER** ignore `#[must_use]` results or silence Clippy lints globally (`#![allow(warnings)]`).

## 4. Verification & Vulnerability Commands
```bash
python tools/systems_safety_auditor.py . --format markdown
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
cargo audit          # CVE scan on Cargo.lock (when installed)
cargo +nightly miri test  # UB & aliasing check on unsafe code
```

## 5. Pre-Delivery Checklist
- [ ] `python tools/systems_safety_auditor.py .` reports `0` critical/high findings.
- [ ] `cargo clippy --all-targets -- -D warnings` and `cargo test` exit `0`.
- [ ] Every `unsafe` block has a `// SAFETY:` proof; every `extern "C"` boundary uses `catch_unwind`.
- [ ] Zero blocking I/O or `std::sync::Mutex` held across `.await` in Tokio tasks.

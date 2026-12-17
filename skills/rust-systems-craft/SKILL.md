---
name: rust-systems-craft
description: >-
  Design memory-safe, zero-cost Rust systems with clean ownership/lifetime
  boundaries, documented unsafe invariants, non-blocking Tokio async patterns,
  thiserror/anyhow error hierarchies, and Cargo workspace/clippy discipline.
triggers:
  - rust
  - cargo
  - tokio
  - ownership
  - lifetime
  - unsafe
  - clippy
  - thiserror
tools:
  - tools/security_code_auditor.py
  - tools/architecture_dep_auditor.py
  - memory:search_memory
priority: high
---

# Rust Systems Craft

Make illegal states unrepresentable via the type system, keep `unsafe` tiny and auditable, and respect async executor threads.

## 1. Ownership, Borrowing & Error Architecture
- **Borrow Before Cloning**: Accept `&str`, `&[T]`, or `impl AsRef<Path>` on read-only APIs; clone only when ownership transfer is genuinely required.
- **Library vs Application Errors**: Use `thiserror` typed error enums in library crates so callers can match variants; use `anyhow` (or `eyre`) with `.context("...")` at application/CLI boundaries.
- **No Production Panics**: Replace `.unwrap()` / `.expect()` on fallible runtime input with `?`, `ok_or_else`, or explicit recovery. Reserve `.expect("invariant reason")` for provably impossible states.

## 2. `unsafe` Discipline & Tokio Async Hygiene
- **Mandatory `// SAFETY:` Comment**: Every `unsafe` block or `unsafe fn` MUST carry an explicit `// SAFETY:` comment proving every precondition upheld by the caller/module. Wrap FFI or pointer ops inside minimal safe abstractions.
- **Never Block Tokio Workers**: Never run synchronous `std::fs`, heavy CPU compression, or `std::sync::Mutex` held across `.await` points inside Tokio async tasks. Use `tokio::task::spawn_blocking` for blocking/CPU work and `tokio::sync::Mutex` only when a lock must span `.await`.
- **Bounded Channels**: Prefer `tokio::sync::mpsc::channel(capacity)` over unbounded channels to guarantee backpressure.
- See [references/unsafe-tokio-checklist.md](./references/unsafe-tokio-checklist.md).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** sprinkle `.clone()` everywhere to fight the borrow checker without examining data ownership.
- **NEVER** hold a `std::sync::MutexGuard` across an `.await` point (deadlock hazard).
- **NEVER** add `unsafe` blocks without a `// SAFETY:` proof and unit/Miri test coverage.
- **NEVER** ignore `#[must_use]` results or silence Clippy warnings globally.

## 4. Verification Commands
```bash
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
```

## 5. Pre-Delivery Checklist
- [ ] `cargo clippy -- -D warnings` and `cargo test` exit `0`.
- [ ] Every `unsafe` block has a clear `// SAFETY:` justification and minimal scope.
- [ ] Zero blocking I/O or `std::sync::Mutex` held across `.await` in Tokio tasks.

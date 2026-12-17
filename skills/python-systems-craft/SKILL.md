---
name: python-systems-craft
description: >-
  Write production-grade Python 3.10+ systems with strict static typing
  (mypy/pyright), clean asyncio concurrency, modern pyproject.toml/uv packaging,
  FastAPI/Django layering, and GIL/memory bottleneck profiling.
triggers:
  - python
  - pyproject
  - uv
  - mypy
  - pyright
  - asyncio
  - fastapi
  - django
  - gil
tools:
  - tools/security_code_auditor.py
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# Python Systems Craft

Build deterministic, type-safe, observable Python applications that scale cleanly without async deadlocks, mutable-default traps, or memory bloat.

## 1. Strict Static Typing & Data Modeling
- **Annotate Public Boundaries**: Every function signature, return type, and class attribute carries explicit type annotations (`from __future__ import annotations`, `TypedDict`, `Protocol`, `dataclass(slots=True)`, or Pydantic v2 models).
- **Avoid `Any` Leaks**: Use `object` or narrow `TypeGuard` / `isinstance` checks when accepting untrusted external payloads.
- **Explicit Context Managers**: Manage files, SQLite/DB connections, HTTP clients, and locks with `with` / `async with` (remember: `sqlite3.connect()`'s context manager commits/rolls back but does NOT close the handle—wrap with `@contextmanager` + `finally: conn.close()`).

## 2. Asyncio & GIL Concurrency Discipline
- **Never Block the Event Loop**: Never call `time.sleep()`, synchronous `requests`, blocking file hashing, or CPU-heavy loops inside `async def`. Offload blocking I/O via `asyncio.to_thread()` and CPU-bound work via `ProcessPoolExecutor`.
- **Task Supervision**: Keep strong references to background `asyncio.create_task()` handles (or use `asyncio.TaskGroup` in 3.11+) so tasks are neither garbage-collected mid-flight nor silently swallow exceptions.
- **Structured Cancellation**: Catch `asyncio.CancelledError` only for cleanup and always re-raise it.
- See [references/typing-async-pitfalls.md](./references/typing-async-pitfalls.md).

## 3. Packaging, Frameworks & Profiling
- **Modern Packaging**: Declare metadata, dependencies, and tool configs (`ruff`, `mypy`, `pytest`) in `pyproject.toml`; use `uv` or pinned lockfiles for reproducible builds.
- **Memory & Hot Paths**: Prefer generators/iterators over materializing giant lists; use `slots=True` on high-cardinality dataclasses; profile with `cProfile`, `py-spy`, or `tracemalloc` before optimizing.

## 4. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use mutable default arguments (`def f(items=[])` -> use `items: list[str] | None = None`).
- **NEVER** write bare `except:` or `except Exception: pass` that hides failures.
- **NEVER** use `pickle.loads()`, `eval()`, `exec()`, `yaml.load()` (use `safe_load`), or `subprocess(..., shell=True)` on untrusted input.
- **NEVER** spawn unbounded `asyncio.gather(*ten_thousand_tasks)` without an `asyncio.Semaphore`.

## 5. Verification Commands
```bash
ruff check .
mypy . # or pyright
pytest -q
```

## 6. Pre-Delivery Checklist
- [ ] Zero untyped public boundaries or mutable default arguments.
- [ ] All blocking I/O isolated from `async def` loops; external HTTP calls have explicit timeouts.
- [ ] Linter, typechecker, and `pytest` executed fresh with exit code `0`.

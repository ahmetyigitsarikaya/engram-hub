# Python Typing & Asyncio Pitfalls Reference

| Pitfall | Broken Pattern | Safe Pattern |
| :--- | :--- | :--- |
| Mutable default | `def add(x, bag=[]):` | `def add(x, bag: list[str] \| None = None):` |
| Blocking in async | `async def get(): return requests.get(url)` | `async with httpx.AsyncClient(timeout=10) as c:` |
| Fire-and-forget GC | `asyncio.create_task(job())` | Store in `background_tasks: set[asyncio.Task]` with `add_done_callback(discard)` |
| SQLite Windows lock | `with sqlite3.connect(p) as conn:` | `@contextmanager` with `finally: conn.close()` |
| Swallowing cancel | `except BaseException:` | `except Exception:` (let `CancelledError` / `KeyboardInterrupt` propagate) |

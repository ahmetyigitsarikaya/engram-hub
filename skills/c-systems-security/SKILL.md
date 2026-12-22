---
name: c-systems-security
description: >-
  Write memory-safe, CERT-C compliant C11/C17/C23 systems code with strict
  buffer bounds, format-string immunity, checked integer arithmetic, safe
  allocator discipline, C/Rust FFI boundaries, and sanitizer/fuzzer verification.
triggers:
  - c language
  - c11
  - c17
  - c23
  - cert-c
  - malloc
  - buffer overflow
  - format string
  - ffi
  - posix
tools:
  - tools/systems_safety_auditor.py
  - tools/security_code_auditor.py
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# C Systems & Memory Security (C11/C17/C23)

Treat every external byte, length, and pointer as hostile. Prevent buffer overflows, format-string exploits, integer overflows, and use-after-free by construction.

## 1. Buffer, String & Format-String Immunity
- **Ban Unbounded APIs**: Never use `gets`, `strcpy`, `strcat`, `sprintf`, `vsprintf`, `scanf("%s")`, or `alloca`. Always pass explicit destination capacities (`snprintf`, `strnlen`, `memcpy` with verified bounds).
- **Constant Format Strings Only**: Never pass variable or user-controlled data as the format argument to `printf`, `fprintf`, `snprintf`, or `syslog`—always use `printf("%s", msg)`.
- **Explicit Length Contracts**: Every buffer parameter MUST travel with its `size_t len` parameter; validate `len > 0` and `offset <= len` before indexing or slicing.

## 2. Allocator, Lifetime & Integer Overflow Discipline
- **Check Every Allocation**: Always check `malloc` / `calloc` / `realloc` for `NULL`. Never assign `ptr = realloc(ptr, n)` directly (use a temporary pointer to prevent leaks on failure).
- **Prevent Use-After-Free & Double-Free**: Immediately set pointers to `NULL` after `free(ptr)` (`ptr = NULL;`), and define single clear ownership for every heap object.
- **Checked Arithmetic**: Guard `count * elem_size` against `SIZE_MAX` wrap-around (`__builtin_mul_overflow` / `ckd_mul` in C23) before allocating buffers.
- **Sizeof Trap**: Use `sizeof(*ptr)` rather than `sizeof(ptr)` when sizing allocations or `memcpy` targets.
- **Safe Command & Temp Files**: Never pass untrusted input to `system()` or `popen()` (use `execve`/`posix_spawn` with argv arrays); replace `mktemp`/`tmpnam` with `mkstemp`.

## 3. C ↔ Rust / C++ FFI Boundaries
- Expose opaque handles (`typedef struct foo foo_t;`) with explicit `_create` / `_destroy` pairs and documented error codes (`int` / `enum`).
- Never transfer ownership across mismatched allocators—memory allocated in C must be freed by C.

## 4. Verification Commands
```bash
python tools/systems_safety_auditor.py . --format markdown
cc -std=c17 -Wall -Wextra -Werror -Wpedantic -Wconversion -Wformat=2 -fsanitize=address,undefined -g src/*.c -o build/test_bin
./build/test_bin
```

## 5. Pre-Delivery Checklist
- [ ] `python tools/systems_safety_auditor.py .` reports `0` critical/high C safety findings.
- [ ] Zero unbounded C string/buffer APIs, variable format strings, or unchecked allocations.
- [ ] Clean build with `-Wall -Wextra -Wformat=2 -fsanitize=address,undefined` and passing tests.

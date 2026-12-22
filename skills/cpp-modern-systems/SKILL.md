---
name: cpp-modern-systems
description: >-
  Write modern, memory-safe C++20/23 systems using RAII, smart pointers,
  std::span/std::expected, CERT-C++ safety rules, target-based CMake,
  sanitizer verification (ASan/UBSan/TSan), and data-oriented layouts.
triggers:
  - c++
  - cpp
  - cmake
  - raii
  - smart pointer
  - asan
  - ubsan
  - tsan
  - cert-cpp
  - cache locality
tools:
  - tools/systems_safety_auditor.py
  - tools/security_code_auditor.py
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# Modern C++20/23 Systems Engineering & Safety

Eliminate raw owning pointers, buffer bugs, and undefined behavior by construction. Let RAII, value semantics, static analysis, and sanitizers enforce correctness.

## 1. Memory Safety, RAII & Value Semantics
- **Rule of Zero**: Compose types from RAII members (`std::unique_ptr`, `std::vector`, `std::string`, `std::jthread`, `std::scoped_lock`) so custom destructors/copy/move operators are unnecessary.
- **Explicit Ownership**: Use `std::unique_ptr<T>` (`std::make_unique`) for exclusive ownership, `std::shared_ptr<T>` only for genuine shared lifetimes, and non-owning `T&` / `std::span<T>` / `std::string_view` for views.
- **Bounds & Lifetime Safety**: Prefer `.at()` or `std::span` bounds checks on untrusted indices; never return `std::string_view` or `std::span` referring to a local temporary. Prefer `std::expected` (C++23) or typed error enums over raw error codes.
- **Ban Unsafe Casts & C Sinks**: Avoid `reinterpret_cast` (use `std::bit_cast` in C++20), `const_cast`, `gets`/`strcpy`/`sprintf`, `system()`/`popen()`, and variable format strings (`printf(var)`).
- **Data-Oriented Performance**: Favor contiguous `std::vector` / Struct-of-Arrays (SoA) over pointer-chasing linked lists for hot loops to maximize L1/L2 cache locality.

## 2. Target-Based CMake & Sanitizer Discipline
- **Modern CMake (`3.20+`)**: Use `target_include_directories`, `target_link_libraries`, and `target_compile_options` (`PRIVATE`/`PUBLIC`/`INTERFACE`)—never global `include_directories()` or `add_definitions()`.
- **High Warning Bar**: Enable `-Wall -Wextra -Wpedantic -Wconversion -Wformat=2` (GCC/Clang) or `/W4 /permissive-` (MSVC).
- **Mandatory Sanitizer Runs**: Test debug/CI builds under AddressSanitizer + UndefinedBehaviorSanitizer (`-fsanitize=address,undefined`) and ThreadSanitizer (`-fsanitize=thread`) for concurrent code. See [references/sanitizers-cmake.md](./references/sanitizers-cmake.md).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use raw `new` / `delete` in application logic (`std::make_unique` instead).
- **NEVER** call unsafe C buffer functions (`strcpy`, `sprintf`, `gets`, `strcat`) or variable format strings—use `std::format`, `snprintf`, or `std::string`.
- **NEVER** ignore signed/unsigned conversion warnings or rely on signed integer overflow (UB).
- **NEVER** leak raw `std::thread` without joining (`std::jthread` preferred).

## 4. Verification Commands
```bash
python tools/systems_safety_auditor.py . --format markdown
cmake -B build -DCMAKE_BUILD_TYPE=Debug -DENABLE_SANITIZERS=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

## 5. Pre-Delivery Checklist
- [ ] `python tools/systems_safety_auditor.py .` reports `0` critical/high findings.
- [ ] Zero raw owning `new`/`delete`, unsafe C buffer APIs, or variable format strings.
- [ ] Clean build under `-Wall -Wextra` / `/W4` and passing `ctest` (with ASan/UBSan where supported).
- [ ] Move semantics (`noexcept` move constructors) and `const`-correctness verified.

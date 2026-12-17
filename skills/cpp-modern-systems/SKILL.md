---
name: cpp-modern-systems
description: >-
  Write modern, memory-safe C++20/23 systems using RAII, smart pointers,
  move semantics, target-based CMake, sanitizer verification (ASan/UBSan/TSan),
  data-oriented design, and cache-friendly layouts.
triggers:
  - c++
  - cpp
  - cmake
  - raii
  - smart pointer
  - asan
  - ubsan
  - tsan
  - cache locality
tools:
  - tools/security_code_auditor.py
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# Modern C++20/23 Systems Engineering

Eliminate raw owning pointers and undefined behavior by construction. Let RAII, value semantics, and sanitizers enforce correctness.

## 1. Memory Safety, RAII & Value Semantics
- **Rule of Zero**: Prefer types composed of RAII members (`std::unique_ptr`, `std::vector`, `std::string`, `std::jthread`, `std::scoped_lock`) so custom destructors/copy/move operators are unnecessary.
- **Explicit Ownership**: Use `std::unique_ptr<T>` for exclusive ownership, `std::shared_ptr<T>` only when shared lifetime is genuinely needed, and non-owning `T&` / `std::span<T>` / `std::string_view` for views.
- **Bounds & Lifetime Safety**: Prefer `.at()` or `std::span` bounds checks on untrusted indices; never return `std::string_view` or `std::span` referring to a local temporary.
- **Data-Oriented Performance**: Favor contiguous `std::vector` / Struct-of-Arrays (SoA) over pointer-chasing linked lists for hot loops to maximize L1/L2 cache locality.

## 2. Target-Based CMake & Sanitizer Discipline
- **Modern CMake (`3.20+`)**: Use `target_include_directories`, `target_link_libraries`, and `target_compile_options` (`PRIVATE`/`PUBLIC`/`INTERFACE`)—never global `include_directories()` or `add_definitions()`.
- **High Warning Bar**: Enable `-Wall -Wextra -Wpedantic -Wconversion` (GCC/Clang) or `/W4 /permissive-` (MSVC).
- **Mandatory Sanitizer Runs**: Test debug/CI builds under AddressSanitizer + UndefinedBehaviorSanitizer (`-fsanitize=address,undefined`) and ThreadSanitizer (`-fsanitize=thread`) for concurrent code. See [references/sanitizers-cmake.md](./references/sanitizers-cmake.md).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use `new` / `delete` directly in application logic (`std::make_unique` instead).
- **NEVER** call unsafe C buffer functions (`strcpy`, `sprintf`, `gets`, `strcat`)—use `std::format`, `snprintf`, or `std::string`.
- **NEVER** ignore signed/unsigned conversion warnings or rely on signed integer overflow (UB).
- **NEVER** leak raw `std::thread` without joining (`std::jthread` preferred).

## 4. Verification Commands
```bash
cmake -B build -DCMAKE_BUILD_TYPE=Debug -DENABLE_SANITIZERS=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

## 5. Pre-Delivery Checklist
- [ ] Zero raw owning `new`/`delete` or unsafe C string APIs (`strcpy`/`sprintf`/`gets`).
- [ ] Clean build under `-Wall -Wextra` / `/W4` and passing `ctest` (with ASan/UBSan where supported).
- [ ] Move semantics (`noexcept` move constructors) and `const`-correctness verified.

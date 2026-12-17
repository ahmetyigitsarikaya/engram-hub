---
name: csharp-dotnet-craft
description: >-
  Architect modern C# 12/13 and .NET 8/9 applications with deadlock-free
  async/await, correct DI lifetimes, N+1-free EF Core queries, Span<T>
  low-allocation patterns, and clean ASP.NET Core / MAUI desktop boundaries.
triggers:
  - c#
  - csharp
  - dotnet
  - aspnet
  - ef core
  - maui
  - span
  - dependency injection
tools:
  - tools/security_code_auditor.py
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# Modern C# & .NET Craft

Leverage nullable reference types, `CancellationToken` propagation, value-type allocations (`Span<T>`/`Memory<T>`), and strict DI lifetime boundaries.

## 1. Async/Await & Concurrency Discipline
- **Async All the Way**: Never block on async calls with `.Result`, `.Wait()`, or `.GetAwaiter().GetResult()` (sync-over-async causes thread-pool starvation and UI/SynchronizationContext deadlocks).
- **Propagate `CancellationToken`**: Accept `CancellationToken ct = default` on every async API, EF Core query, and `HttpClient` call.
- **Avoid `async void`**: Use `async Task` everywhere except top-level UI event handlers (and wrap those in `try/catch` to prevent unhandled process crashes).
- **Library Code**: Use `.ConfigureAwait(false)` inside reusable class libraries; omit it in ASP.NET Core app layers where no `SynchronizationContext` exists.

## 2. DI Lifetimes, EF Core & Performance
- **DI Captive Dependency Rule**: Never inject a `Scoped` service (like `DbContext`) into a `Singleton` service. Enable `ValidateScopes = true` and `ValidateOnBuild = true`.
- **EF Core Query Hygiene**: Use `.AsNoTracking()` for read-only queries, project directly with `.Select(...)` into DTOs, use `.AsSplitQuery()` when multi-collection `.Include()` causes Cartesian explosion, and never materialize `.ToList()` before `.Where()`.
- **Low-Allocation Hot Paths**: Use `Span<T>`, `ReadOnlySpan<char>`, `ArrayPool<T>`, and `IHttpClientFactory` (never `new HttpClient()` per request—prevents socket exhaustion).
- See [references/async-ef-pitfalls.md](./references/async-ef-pitfalls.md).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use `BinaryFormatter` (insecure deserialization) or raw string-interpolated `FromSqlRaw($"...{userInput}")` (use `FromSqlInterpolated`).
- **NEVER** disable `<Nullable>enable</Nullable>` or silence null warnings with `!` everywhere.
- **NEVER** instantiate `new HttpClient()` inside a `using` loop (TIME_WAIT port exhaustion).

## 4. Verification Commands
```bash
dotnet build --warnaserror
dotnet test --no-build --verbosity normal
```

## 5. Pre-Delivery Checklist
- [ ] Zero sync-over-async (`.Result`/`.Wait()`) or `async void` outside event handlers.
- [ ] Nullable reference types enabled; DI scopes validated; `CancellationToken` threaded through I/O.
- [ ] `dotnet build` and `dotnet test` pass with `0` errors.

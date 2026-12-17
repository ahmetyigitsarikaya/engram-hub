---
name: go-concurrency-craft
description: >-
  Build idiomatic, race-free Go services with strict context.Context
  propagation, goroutine lifecycle management, channel/mutex discipline,
  wrapped errors (%w), small consumer-side interfaces, and -race verification.
triggers:
  - go
  - golang
  - goroutine
  - channel
  - context
  - race detector
  - go vet
tools:
  - tools/security_code_auditor.py
  - tools/architecture_dep_auditor.py
  - memory:search_memory
priority: high
---

# Go Concurrency & Idiomatic Craft

Clear is better than clever. Every goroutine must have an explicit owner and a guaranteed termination path.

## 1. Concurrency & Lifecycle Safety
- **Always Propagate `context.Context`**: Pass `ctx` as the first parameter of every I/O, DB, RPC, and worker function—never store `context.Context` inside a struct.
- **No Orphan Goroutines**: Before typing `go func()`, prove how it exits on cancellation (`ctx.Done()`), error, or shutdown. Coordinate worker groups with `errgroup.WithContext` or `sync.WaitGroup`.
- **Channels vs Mutexes**: Use channels for ownership transfer, pipelines, and fan-out/fan-in; use `sync.Mutex` / `sync.RWMutex` for simple shared-memory state protection.
- **Always Run `-race`**: Execute `go test -race ./...` on every concurrent package. See [references/concurrency-patterns.md](./references/concurrency-patterns.md).

## 2. Interfaces, Errors & HTTP Hygiene
- **Accept Interfaces, Return Structs**: Define small 1–3 method interfaces on the *consumer* side, not giant producer-side interfaces.
- **Error Wrapping & Inspection**: Wrap errors with domain context (`fmt.Errorf("load user %s: %w", id, err)`) and inspect via `errors.Is` / `errors.As`.
- **Hardened `http.Server` & `http.Client`**: Always set explicit `ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout`, and client `Timeout`—never rely on `http.DefaultClient` (infinite timeout) in production.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** ignore returned errors (`_ = file.Close()` on writes without logging/handling).
- **NEVER** launch goroutines in HTTP handlers without bounded concurrency and graceful shutdown.
- **NEVER** set `tls.Config{InsecureSkipVerify: true}` in production HTTP clients.
- **NEVER** use `panic()` for recoverable runtime or validation errors.

## 4. Verification Commands
```bash
gofmt -l .
go vet ./...
go test -race -count=1 ./...
```

## 5. Pre-Delivery Checklist
- [ ] `go vet ./...` and `go test -race ./...` exit `0`.
- [ ] Every goroutine respects `ctx.Done()` and drains cleanly on shutdown.
- [ ] Explicit timeouts configured on all HTTP servers, clients, and DB queries.

# Go Concurrency Patterns Reference

- **Bounded Worker Pool**: Use `errgroup.Group` with `g.SetLimit(N)` so burst traffic cannot exhaust memory or file descriptors.
- **Graceful HTTP Shutdown**: Listen for `signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)` then call `srv.Shutdown(shutdownCtx)` with a 10–15s timeout.
- **Closing Channels**: Only the **sender** closes a channel—never the receiver.

# Rust `unsafe` & Tokio Async Checklist

1. **Every `unsafe` block**:
   - Pointer alignment, non-nullness, and valid lifetime proven in `// SAFETY:`.
   - No aliasing `&mut T` references created simultaneously (UB).
   - Run `cargo +nightly miri test` on pointer/FFI modules when available.
2. **Tokio Async**:
   - CPU work > 100µs -> `tokio::task::spawn_blocking` or dedicated `rayon` pool.
   - Graceful shutdown via `CancellationToken` (`tokio_util::sync`) + bounded drain timeout.
   - Cancellation safety verified on `tokio::select!` branches.

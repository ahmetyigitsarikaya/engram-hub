---
name: desktop-app-craft
description: >-
  Build secure, native-feeling desktop apps with Tauri v2, Qt/PySide6, or
  Electron/WebView2. Enforces hardened IPC capability boundaries, window and
  system-tray lifecycles, code signing, and verified auto-update pipelines.
triggers:
  - tauri
  - qt
  - pyside6
  - electron
  - webview2
  - desktop app
  - ipc
  - system tray
  - auto-update
tools:
  - tools/security_code_auditor.py
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# Desktop Application Craft (Tauri v2 / Qt / Electron)

Desktop apps run with full OS user privileges. A single XSS or loose IPC handler becomes remote code execution (RCE).

## 1. Hardened IPC & Sandbox Boundaries
- **Principle of Least Privilege**:
  - **Tauri v2**: Scope every plugin and command strictly via `capabilities/*.json`; never expose generic `run_shell` or unrestricted filesystem write commands to the webview.
  - **Electron**: Enforce `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, and a strict `Content-Security-Policy`. Expose only narrow, validated channels through `preload.ts` (`contextBridge.exposeInMainWorld`).
  - **Qt / PySide6**: Never block the GUI main thread—run I/O and compute in `QThreadPool` / `QRunnable` workers and communicate via typed `Signal`/`Slot` pairs.
- **Canonical Path Validation**: Validate every file path passed from UI to native backend with canonical resolution (`resolve()`) and allowlist root checks.

## 2. Native Lifecycle, Packaging & Auto-Updates
- **Window & System Tray Hygiene**: Persist window bounds/monitor safety (clamp to visible display if secondary monitor disconnected), support single-instance locking, clean tray icon teardown on exit, and native OS menus/shortcuts (`Cmd` on macOS, `Ctrl` on Windows/Linux).
- **Signed Artifacts & Verified Updates**: Sign installers (macOS notarization, Windows Authenticode) and verify cryptographic signatures (ed25519 / minisign) on every auto-update payload before applying.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** enable `nodeIntegration: true` or disable `contextIsolation` / `webSecurity` in Electron.
- **NEVER** load untrusted remote HTTP URLs inside a privileged desktop webview.
- **NEVER** block the Qt/Electron/Tauri main UI thread with synchronous disk, DB, or network calls.
- **NEVER** ship unsigned auto-update downloads over plain HTTP.

## 4. Verification Commands
```bash
# Tauri v2: cargo clippy --manifest-path src-tauri/Cargo.toml && npm run build
# Qt/PySide6: ruff check . && pytest -q
# Electron: npx tsc --noEmit && npm test
```

## 5. Pre-Delivery Checklist
- [ ] IPC channels strictly allowlisted and input-validated; sandbox/contextIsolation enabled.
- [ ] Long-running tasks offloaded from GUI thread; graceful shutdown cleans up child processes/tray.
- [ ] Build, typecheck, and automated tests pass cleanly.

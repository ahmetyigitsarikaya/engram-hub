---
name: mobile-crossplatform
description: >-
  Architect React Native/Expo and Flutter mobile apps with secure token
  storage, least-privilege permissions, offline-first sync queues, smooth
  60/120 FPS rendering, safe navigation, and battery/network budgets.
triggers:
  - react native
  - expo
  - flutter
  - mobile
  - ios
  - android
  - offline-first
  - mobile fps
tools:
  - tools/security_code_auditor.py
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# Mobile Cross-Platform Engineering (React Native / Expo / Flutter)

Mobile devices have constrained batteries, flaky networks, strict OS lifecycle kills, and unforgiving frame-time budgets (`16.6ms` at 60Hz, `8.3ms` at 120Hz).

## 1. Security, Permissions & Storage
- **Hardware-Backed Secret Storage**: Store OAuth/JWT tokens and encryption keys ONLY in `expo-secure-store` / `react-native-keychain` / `flutter_secure_storage` (Keychain/Keystore)—never in plain `AsyncStorage` or `SharedPreferences`.
- **Just-In-Time Permissions**: Request camera, location, or notification permissions only at the exact moment the user triggers that feature, with a clear rationale screen and graceful fallback if denied.
- **Deep Link & Input Validation**: Validate all incoming deep-link / universal-link parameters as untrusted external input.

## 2. Offline-First Sync & 60/120 FPS Performance
- **Local-First State**: Persist critical user drafts and queues in local SQLite (`expo-sqlite` / Drift / Isar) with idempotent mutation keys and exponential-backoff retry when connectivity returns.
- **Virtualized Lists & UI Thread Hygiene**: Use `FlashList` / `FlatList` (with stable `keyExtractor` and memoized row items) or Flutter `ListView.builder` with `const` widgets. Run gestures and animations on the native UI thread (`react-native-reanimated` worklets / Flutter `CustomPainter`), never bridging per-frame JS callbacks.
- **Battery & Network Discipline**: Batch telemetry, cancel in-flight requests on screen unmount, pause timers/sensors when app enters background, and downscale images to display resolution.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** store auth tokens or PII in unencrypted `AsyncStorage` / `SharedPreferences`.
- **NEVER** render long scrollable feeds using `.map()` inside a `ScrollView` (OOM and dropped frames).
- **NEVER** bundle secret API keys inside the mobile binary (assume the APK/IPA will be decompiled—proxy sensitive keys through your backend).
- **NEVER** ignore safe-area insets, keyboard avoidance, or OS font-scaling accessibility settings.

## 4. Verification Commands
```bash
# React Native / Expo:
npx tsc --noEmit && npx expo-doctor && npm test
# Flutter:
flutter analyze && flutter test
```

## 5. Pre-Delivery Checklist
- [ ] Secrets stored only in Keychain/Keystore; zero hardcoded backend secrets in app bundle.
- [ ] Lists virtualized; animations run on UI thread; safe areas & keyboard overlap checked.
- [ ] Offline/timeout states handled gracefully without data loss.

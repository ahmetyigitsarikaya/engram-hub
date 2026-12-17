---
name: i18n-localization
description: >-
  Build clean multi-language software (TR/EN/global) handling Unicode, Turkish
  casing/collation traps (I/ı/İ/i), ICU pluralization, timezones, currency
  formatting, RTL layout directionality, and strict translation-key hygiene.
triggers:
  - i18n
  - l10n
  - localization
  - translation
  - rtl
  - pluralization
  - timezone
  - currency
  - unicode
tools:
  - memory:search_memory
priority: medium
---

# Internationalization & Localization (i18n / l10n)

Localization breaks when developers concatenate translated fragments, assume ASCII casing, or hardcode US dates and LTR margins.

## 1. Unicode, Turkish Casing & Formatting Discipline
- **Respect Locale-Specific Casing**: In Turkish (`tr-TR`), uppercase of `i` is `İ` and lowercase of `I` is `ı`. Always use locale-aware `Intl.Collator` / `toLocaleLowerCase('tr-TR')` for user-facing sorting/display, and explicit ASCII/Unicode normalization for identifiers and search indexes.
- **Full-Sentence ICU Messages**: Never concatenate `"You have " + count + " items"`. Use ICU MessageFormat (`{count, plural, =0 {No items} one {# item} other {# items}}`) so languages with distinct plural rules translate naturally.
- **Dates, Timezones & Currency**: Store timestamps in UTC ISO-8601 (`2026-12-17T13:00:00Z`) and money in integer minor units (`amount_minor`, `currency: "TRY" | "USD"`). Format at the UI edge using `Intl.DateTimeFormat` and `Intl.NumberFormat`.

## 2. RTL Readiness & Translation Key Hygiene
- **Logical CSS Properties**: Use `margin-inline-start` / `padding-inline-end` (Tailwind `ms-*`, `me-*`, `ps-*`, `pe-*`, `text-start`) instead of `left`/`right` so switching `<html dir="rtl">` flips layouts automatically.
- **Typed Key Namespaces**: Organize keys by feature (`billing.invoice.empty_title`), enforce key parity across locale JSON files in CI, and fallback gracefully to default locale without rendering raw key strings.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** concatenate partial translated strings or hardcode word order across languages.
- **NEVER** use floating-point numbers (`float`) for currency arithmetic.
- **NEVER** store local timezone-naive timestamps without an explicit timezone offset.
- **NEVER** use country flags as language selectors (language != country).

## 4. Verification Commands
```bash
# Verify locale JSON parity & valid UTF-8 encoding across all locale files
pytest -q
```

## 5. Pre-Delivery Checklist
- [ ] Zero hardcoded user-facing strings left outside locale dictionaries.
- [ ] All timestamps stored UTC; all currency stored in minor integer units.
- [ ] Turkish (`İ/ı/ş/ğ/ü/ö/ç`) and RTL/long-string expansion (30%+ longer labels) tested without UI clipping.

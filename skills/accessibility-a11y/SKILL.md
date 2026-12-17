---
name: accessibility-a11y
description: >-
  Guarantee WCAG 2.2 AA/AAA accessibility with semantic HTML landmarks, full
  keyboard navigation and focus trapping, accurate ARIA roles/states, contrast
  ratios, reduced-motion respect, and screen-reader verification.
triggers:
  - a11y
  - accessibility
  - wcag
  - aria
  - keyboard
  - focus trap
  - screen reader
  - contrast
tools:
  - tools/seo_a11y_auditor.py
  - tools/frontend_auditor.py
  - memory:search_memory
priority: high
---

# Accessibility Engineering (WCAG 2.2 AA/AAA)

Accessibility is semantic architecture, not an ARIA Band-Aid. First Rule of ARIA: **use native HTML elements (`<button>`, `<a>`, `<input>`, `<dialog>`, `<nav>`, `<main>`) whenever they exist.**

## 1. Keyboard, Focus & Semantic Structure
- **100% Keyboard Operable**: Every interactive action must be reachable via `Tab`/`Shift+Tab`, triggered with `Enter`/`Space`, and dismissed with `Escape`—zero keyboard traps except intentional modal focus traps (which restore focus to the trigger element on close).
- **Visible Focus Indicators**: Never write `outline: none` without providing a high-contrast `:focus-visible` ring (`>= 3:1` contrast against adjacent surfaces, WCAG 2.2 Focus Appearance).
- **Landmarks & Heading Hierarchy**: Include `<html lang="...">`, a skip-to-content link, `<header>`, `<nav>`, `<main>`, `<footer>`, exactly one `<h1>`, and sequential headings (`h1 -> h2 -> h3`, never skipping levels).
- **Forms & Errors**: Associate every `<input>`/`<select>`/`<textarea>` with an explicit `<label htmlFor="...">`, link validation messages via `aria-describedby` + `aria-invalid="true"`, and announce dynamic status updates using `aria-live="polite"`.

## 2. Contrast, Targets & Motion
- **Contrast Thresholds**: `>= 4.5:1` for normal text (`< 18pt` / `< 14pt bold`), `>= 3:1` for large text, icons, and interactive borders. Never rely on color alone to convey error/success state (pair with icon or text).
- **Target Size (WCAG 2.2)**: Interactive touch/click targets should be at least `24x24px` (prefer `44x44px` on mobile).
- **Motion & Media**: Honor `@media (prefers-reduced-motion: reduce)`; provide descriptive `alt` text on informative images and `alt=""` on purely decorative ones. See [references/wcag22-checklist.md](./references/wcag22-checklist.md).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use `<div onClick={...}>` or `<span onClick={...}>` as a button.
- **NEVER** remove focus outlines globally (`*:focus { outline: none }`).
- **NEVER** rely on placeholder text as a substitute for `<label>`.
- **NEVER** ship icon-only buttons without `aria-label` or visually hidden text.

## 4. Verification Commands
```bash
python tools/seo_a11y_auditor.py ./src --fail-on high
python tools/frontend_auditor.py ./src --fail-on-critical
```

## 5. Pre-Delivery Checklist
- [ ] Full keyboard walkthrough (`Tab`, `Shift+Tab`, `Enter`, `Space`, `Esc`) verified.
- [ ] `tools/seo_a11y_auditor.py` passes with `0` critical/high issues.
- [ ] Color contrast >= `4.5:1`, form labels bound, and modals trap/restore focus cleanly.

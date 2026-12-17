---
name: frontend-craft
description: >-
  Craft intentional, non-generic user interfaces free of AI-slop templates.
  Enforces product-derived visual direction, strict neutral + single-accent token
  discipline, typographic hierarchy, 4px/8px spacing rhythm, quiet chrome,
  dark/OLED and light theme mastery, WCAG AA accessibility, and composable
  component architecture. Use for any UI creation, styling, or redesign task.
triggers:
  - frontend
  - ui
  - design
  - layout
  - tailwind
  - css
  - component
  - dark mode
  - dashboard
  - landing page
tools:
  - tools/frontend_auditor.py
  - memory:search_memory
  - memory:save_memory
priority: critical
---

# Frontend Craft — Anti-AI-Slop Design & UI Engineering

Every interface must look designed for **this specific product**, never stamped from an AI template factory. Richness belongs to one or two deliberate content moments (a sharp chart, a real product preview, a tactile visual), while navigation, panels, borders, and chrome stay calm and quiet.

## 1. Mandatory Direction Contract (Before Writing Code)
Before writing JSX/HTML/CSS for any new screen or redesign, establish a 5-line **Direction Contract** derived from the product domain (never from generic buzzwords like *modern, sleek, clean, premium*):
1. **Product**: What it does and for whom in one plain sentence.
2. **Character**: 2–3 concrete tactile adjectives (e.g., *exact, calm, warm* or *dense, crisp, nocturnal*).
3. **World**: The physical material world it belongs to (e.g., paper & ink, precision instruments, editorial print). This determines neutral tinting.
4. **Focal Moment**: 1–2 elements that carry visual weight (a primary chart, an authentic product canvas, a sharp typographic hero). Everything else recedes.
5. **Signature Detail**: One subtle, repeatable motif (e.g., hairline keycaps, live status dot, tabular mono metadata). Never stack five gimmicks.

## 2. Visual Restraint & Color Token Discipline
- **Semantic Tokens Only**: Define and consume CSS custom properties (`--bg-canvas`, `--bg-surface`, `--bg-elevated`, `--border-hairline`, `--text-primary`, `--text-secondary`, `--text-muted`, `--accent-primary`) from [templates/theme-tokens.css](./templates/theme-tokens.css). Never scatter raw hex or arbitrary Tailwind hues across components.
- **60-30-10 Restraint**: One tinted neutral ramp (graphite, zinc, or warm stone) covers 90% of surfaces and text; **one** intentional accent color marks primary actions, active selections, and key metrics.
- **Dark & OLED-Black Discipline**: Build depth through deliberate surface steps (`#000000` / `#090A0C` -> `#111317` -> `#181B21`) and quiet 1px hairlines (`rgba(255,255,255,0.08)`), NOT fuzzy drop shadows or glowing neon outlines.
- **Contrast Gate**: Body text and accent buttons MUST achieve at least `4.5:1` contrast (`3:1` for large display text / UI borders).

## 3. Typography & Hierarchy
- **Max 2 Font Families**: 1 primary grotesque/geometric or editorial sans + 1 monospace for metrics, code, timestamps, and shortcuts.
- **Hierarchy via Size & Tone, Not Weight Spam**: Rely primarily on weights `400` and `500` (`600` sparingly). Use tight tracking (`-0.025em` to `-0.04em`) ONLY on large display headlines; never apply negative tracking to body or micro text.
- **Tabular Numerals**: Always apply `font-variant-numeric: tabular-nums` (`tabular-nums`) to dashboards, prices, counters, tables, and KPIs.
- **Sentence Case**: Use sentence case for navigation, section headings, and buttons (`Paid this month`, not `PAID THIS MONTH` with wide tracking).

## 4. Layout Rhythm & Component Architecture
- **Strict 4px/8px Grid**: All margins, paddings, gaps, and heights sit on 4px increments (`4, 8, 12, 16, 20, 24, 32, 48, 64`). Eliminate arbitrary one-off offsets (`mt-[13px]`, `py-[11px]`).
- **Nested Border Radius Rule**: Inner radius = outer radius minus padding (minimum `4px`). Controls `6–10px`, cards `10–14px`, outer panels `14–18px` (or intentional `0px` architectural sharpness). Not everything is a pill.
- **Break Template Symmetry**: Vary visual rhythm across sections—asymmetric splits, dense data tables next to narrow summary lists, or compact stat strips above a single focal chart.
- **Composable Headless Primitives**: Separate behavior/accessibility (focus trap, keyboard navigation, ARIA states) from presentation. Every interactive target must have visible `:focus-visible` rings and >= `44x44px` touch target on mobile.

See [references/design-tokens.md](./references/design-tokens.md) for concrete ramps and [references/anti-slop-audit.md](./references/anti-slop-audit.md) for the full visual redline rubric.

## 5. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use purple-to-indigo/blue gradients (`from-purple-500 to-indigo-500`), gradient text on headlines, radial glow blobs, floating blurred orbs, or neon borders.
- **NEVER** default to the cliché `Centered Hero -> 3 Symmetrical Icon Cards -> Fake Logo Cloud` layout.
- **NEVER** use emojis (`🚀`, `✨`, `🔥`) as UI icons or decorate labels with `"New ✨"` / `"AI-Powered"` badges. Use one consistent SVG icon set (e.g., Lucide, 16–18px, `1.5px` stroke) inheriting text color.
- **NEVER** nest cards inside cards inside cards, or stack `shadow-2xl` on dark themes.
- **NEVER** use `transition: all` (delegate motion to `ui-motion-microinteractions`).
- **NEVER** ship placeholder copy like `"Welcome back, User! 👋"` or hype words (`supercharge`, `seamless`, `unlock`, `revolutionize`). Pair with `humanizer-copy`.

## 6. Memory Usage (`agent-brain`)
- **Before coding**: Query `search_memory(category="design_system")` and `list_memories(category="preference")` to reuse the user's preferred color ramps, typography, and component tokens.
- **After finishing**: If you crafted a reusable token palette, navigation shell, or data table pattern, persist it via `save_memory(category="design_system" | "frontend_pattern")`.

## 7. Pre-Delivery Verification Checklist
- [ ] Direction Contract (5 lines) defined and reflected consistently in the UI.
- [ ] `python tools/frontend_auditor.py <target_dir>` executed with `0` critical AI-slop or accessibility errors.
- [ ] Zero raw hardcoded brand colors outside token definitions; dark & light themes verified for contrast.
- [ ] Keyboard navigation (`Tab`, `Enter`, `Esc`), visible `:focus-visible`, `alt` attributes, and semantic landmarks (`<header>`, `<main>`, `<nav>`) verified.
- [ ] Responsive behavior verified from `360px` mobile to `1440px+` desktop without horizontal overflow.

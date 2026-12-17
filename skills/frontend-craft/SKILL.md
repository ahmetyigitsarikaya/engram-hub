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
Before writing JSX/HTML/CSS for any new screen or redesign, establish a 5-line **Direction Contract** derived from the product domain (never generic words like *modern, sleek, clean, premium*):
1. **Product**: What it does and for whom in one plain sentence.
2. **Character**: 2–3 concrete tactile adjectives (e.g., *exact, calm, warm* or *dense, crisp, nocturnal*).
3. **World**: Its physical material world (paper & ink, precision instruments, editorial print) setting neutral tinting.
4. **Focal Moment**: 1–2 elements carrying visual weight (primary chart, real product canvas, sharp typographic hero).
5. **Signature Detail**: One subtle, repeatable motif (hairline keycaps, live status dot, tabular mono metadata).

## 2. Visual Restraint & Color Token Discipline
- **Semantic Tokens Only**: Consume CSS custom properties (`--bg-canvas`, `--bg-surface`, `--bg-elevated`, `--border-hairline`, `--text-primary`, `--text-secondary`, `--text-muted`, `--accent-primary`) from [templates/theme-tokens.css](./templates/theme-tokens.css). Never scatter raw hex across components.
- **60-30-10 Restraint**: One tinted neutral ramp covers 90% of surfaces/text; **one** intentional accent marks primary actions and key metrics.
- **Dark & OLED-Black Discipline**: Build depth via surface steps (`#000000`/`#090A0C` -> `#111317` -> `#181B21`) and quiet 1px hairlines (`rgba(255,255,255,0.08)`), NOT drop shadows or neon glows.
- **Contrast Gate**: Body text and accent buttons MUST achieve `>= 4.5:1` contrast (`3:1` for large display/borders).

## 3. Typography & Hierarchy
- **Max 2 Font Families**: 1 grotesque/geometric/editorial sans + 1 monospace for metrics, code, timestamps, and shortcuts.
- **Size & Tone Over Weight Spam**: Rely on weights `400`/`500` (`600` sparingly). Tight tracking (`-0.025em` to `-0.04em`) ONLY on large display headlines; never negative tracking on body/micro text.
- **Tabular Numerals & Sentence Case**: Apply `tabular-nums` to KPIs, prices, and tables. Use sentence case for nav, headings, and buttons (`Paid this month`, not `PAID THIS MONTH`).

## 4. Layout Rhythm & Component Architecture
- **Strict 4px/8px Grid**: All margins, paddings, gaps, and heights sit on 4px increments (`4..64`). Eliminate arbitrary offsets (`mt-[13px]`, `py-[11px]`).
- **Nested Radius**: Inner radius = outer radius minus padding (min `4px`). Controls `6–10px`, cards `10–14px`, panels `14–18px` (or `0px` sharp).
- **Break Symmetry**: Vary rhythm—asymmetric splits, dense tables beside narrow summaries, or compact KPI strips above one focal chart.
- **Accessible Primitives**: Separate focus/ARIA behavior from styling; visible `:focus-visible` rings and `>= 44x44px` mobile touch targets.

See [references/design-tokens.md](./references/design-tokens.md) and [references/anti-slop-audit.md](./references/anti-slop-audit.md).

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

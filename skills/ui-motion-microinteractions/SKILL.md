---
name: ui-motion-microinteractions
description: >-
  Design crisp, GPU-composited, physics-grounded micro-interactions and state
  transitions that reinforce spatial clarity without sluggishness or motion
  sickness. Enforces explicit property transitions, strict duration budgets, and
  prefers-reduced-motion compliance.
triggers:
  - animation
  - motion
  - transition
  - micro-interaction
  - framer motion
  - hover
  - keyframe
tools:
  - tools/frontend_auditor.py
  - memory:search_memory
priority: medium
---

# UI Motion & Micro-Interactions

Motion exists to clarify **causality and spatial state**, never to entertain or stall the user. Fast, tactile feedback beats theatrical choreography.

## 1. Performance & Compositor Rules
- **Compositor-Only Properties**: Animate ONLY `transform`, `opacity`, and `clip-path` (plus instant `background-color` / `border-color` state feedback). Never animate `width`, `height`, `top`, `left`, `margin`, or `padding`—they trigger layout thrashing.
- **Explicit Property Lists**: Always declare exact properties (`transition: transform 140ms cubic-bezier(0.2, 0, 0, 1), opacity 140ms ease-out`).
- **Interruptibility**: Every hover, dropdown, drawer, and modal transition must be immediately interruptible—never block pointer or keyboard input while an animation finishes.

## 2. Duration & Easing Budgets
See [references/motion-tokens.md](./references/motion-tokens.md) for exact CSS/Framer values:
- **Micro-feedback** (button press, checkbox, switch, hover): `80ms–140ms`.
- **Small overlays** (popover, tooltip, dropdown): `140ms–180ms` enter, `100ms–130ms` exit.
- **Large surfaces** (modal, drawer, sheet): `200ms–260ms` enter, `150ms–180ms` exit.
- **Exit faster than enter**: Elements leaving the viewport should clear 20–30% faster than they arrive.

## 3. Accessibility (`prefers-reduced-motion`)
- Wrap all non-essential spatial motion in `@media (prefers-reduced-motion: no-preference)` or replace translate/scale motion with a gentle `100ms` opacity crossfade when `prefers-reduced-motion: reduce` is active.
- Never auto-play infinite looping pulses, bounces, or marquee animations on functional UI controls.

## 4. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** write `transition: all 0.3s ease` or Tailwind `transition-all`.
- **NEVER** apply bouncy/floaty springs (`damping < 18`) to productivity tools, tables, or forms.
- **NEVER** stagger list items beyond `25ms` per item or cap total stagger above `150ms` (users hate waiting to read data).
- **NEVER** add `animate-pulse` or `animate-bounce` to CTA buttons or badges.

## 5. Memory Usage (`agent-brain`)
- Search `frontend_pattern` memories for existing motion tokens or spring presets before introducing new ones; save proven reusable transition hooks/primitives.

## 6. Pre-Delivery Verification Checklist
- [ ] Zero `transition-all` / `transition: all` in modified stylesheets or JSX.
- [ ] Every animated property is GPU-composited (`transform` / `opacity`) or color-only.
- [ ] `@media (prefers-reduced-motion: reduce)` tested and respected.
- [ ] All functional interactions complete within `<= 260ms` and remain interruptible.

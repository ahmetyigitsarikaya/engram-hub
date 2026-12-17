---
name: polish-frontend
description: Audit and elevate an existing UI using frontend_auditor.py, frontend-craft, humanizer-copy, and ui-motion-microinteractions to eliminate AI-slop and establish visual craft.
---

# Workflow: `/polish-frontend`

Use this workflow to transform a generic, rough, or AI-template interface into a sharp, cohesive, product-specific design.

## Steps

1. **Automated Static Audit**
   - Run `python tools/frontend_auditor.py <target_dir>` to capture all concrete AI-slop, accessibility, SEO, spacing, and motion violations.

2. **Establish Direction Contract**
   - Load `skills/frontend-craft/SKILL.md`, `skills/humanizer-copy/SKILL.md`, and `skills/ui-motion-microinteractions/SKILL.md`.
   - Write the 5-line Direction Contract (`Product / Character / World / Focal Moment / Signature Detail`) anchored to the real product.

3. **Execute Ordered Redline Passes**
   - **Pass 1 — Spacing & Grid**: Snap margins, paddings, and gaps to the 4px/8px rhythm; fix sidebar and list alignment.
   - **Pass 2 — Color & Surface**: Enforce 1 neutral ramp + 1 accent + quiet 1px hairlines; strip purple/indigo gradients, neon shadows, and glow blobs.
   - **Pass 3 — Copy & Icons**: Replace hype buzzwords, greetings, and emoji icons with plain reader-first text and a unified SVG icon set.
   - **Pass 4 — Typography & Layout**: Apply clean scale hierarchy, `tabular-nums`, sentence case, and break monotonous 3-card grids.
   - **Pass 5 — Motion & A11y**: Replace `transition-all` with explicit GPU-composited transitions (`<= 220ms`), add `prefers-reduced-motion`, `:focus-visible`, and semantic HTML landmarks.

4. **Re-Audit & Verify**
   - Re-run `python tools/frontend_auditor.py <target_dir> --fail-on-critical` and confirm score improvement and `0` critical defects.
   - Verify build/typecheck passes cleanly.

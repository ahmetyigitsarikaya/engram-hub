# Anti-AI-Slop Redline Audit Rubric

Run this 9-pass audit whenever polishing or reviewing an existing screen:

1. **Spacing Pass**: Verify every padding, margin, and gap sits on the 4px grid. Check sidebar alignment (all icons share one column, labels align cleanly, section labels sit closer to their own group than the previous group).
2. **Color & Surface Pass**: Strip hue-to-hue gradients, background glow blobs, colored drop shadows, and neon borders. Enforce 1 neutral ramp + 1 accent + muted semantic states (`success`, `warning`, `danger`).
3. **Icon Pass**: Replace all decorative emojis with one unified SVG line-icon set (16–18px, 1.5 stroke) colored by text role. Drop meaningless icons before every card heading.
4. **Copy Pass**: Remove greetings (`Welcome back!`), exclamation marks, hype verbs (`supercharge`, `elevate`, `seamless`, `unlock`), and unverifiable claims (`10x faster`). Replace fake placeholders (`123,456`) with plausible domain figures.
5. **Typography Pass**: Limit to <=2 families, weights `400`/`500` (+ rare `600`), sentence case everywhere, `tabular-nums` on all numbers, no negative letter-spacing on small text.
6. **Layout Pass**: Break monotonous 3-column equal card grids. Ensure dashboards use true desktop proportions (`240–280px` sidebar + fluid `1440–1600px` max content) and landing heroes lead with a real product visual or asymmetric split.
7. **Detail Pass**: Enforce nested radius (`inner = outer - padding`), quiet mono metadata instead of glowing pills, single-accent charts with muted gridlines, and visible `:focus-visible` states.
8. **Visual Pass**: Remove decorative filler (floating 3D cubes, glowing grids, abstract purple waves). Every image or diagram must communicate the actual product.
9. **Motion Pass**: Replace `transition: all` with explicit `transform`/`opacity`/`background-color` under `150–220ms` and honor `prefers-reduced-motion`.

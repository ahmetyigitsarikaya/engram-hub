# Design Tokens & Palette Ramps Reference

## 1. Curated Neutral Ramps (Pick One per Product)

### A. Matte Graphite (Developer Tools, Dashboards, Technical SaaS)
- Canvas (Dark): `#0A0B0D` (or true OLED `#000000`)
- Surface 1 (Panels / Sidebar): `#111317`
- Surface 2 (Elevated Cards / Popovers): `#181B21`
- Border Hairline: `rgba(255, 255, 255, 0.08)` (strong: `0.14`)
- Text Primary: `#F4F5F7` | Secondary: `#A0A6B1` | Muted: `#6B7280`

### B. Warm Paper & Ink (Editorial, Notes, Knowledge Tools)
- Canvas (Light): `#FAF9F6`
- Surface 1: `#F2EFE9`
- Surface 2: `#FFFFFF`
- Border Hairline: `rgba(24, 22, 19, 0.10)`
- Text Primary: `#181613` | Secondary: `#57534E` | Muted: `#8A847C`

### C. Crisp Slate (Finance, Analytics, Operations)
- Canvas (Light): `#F8FAFC` | Surface: `#FFFFFF` | Border: `#E2E8F0`
- Text Primary: `#0F172A` | Secondary: `#475569` | Muted: `#64748B`

## 2. Spacing Scale (4px Base Grid)
| Token | Value | Intended Use |
| :--- | :--- | :--- |
| `--space-1` | `4px` | Icon-to-badge nudge, tight vertical stack |
| `--space-2` | `8px` | Icon-to-label gap, compact button padding |
| `--space-3` | `12px` | Input vertical padding, compact list gap |
| `--space-4` | `16px` | Sidebar padding, dense panel padding |
| `--space-5` | `20px` | Standard card padding |
| `--space-6` | `24px` | Generous card padding, section sub-gap |
| `--space-8` | `32px` | Page gutter, major layout split gap |
| `--space-12` | `48px` | Section separation (app) |
| `--space-16` | `64px` | Section separation (marketing/landing) |

## 3. Typography Scale
| Role | Size | Weight | Line Height | Tracking |
| :--- | :--- | :--- | :--- | :--- |
| Display Hero | `clamp(2.25rem, 4.5vw, 3.75rem)` | `500`–`600` | `1.05` | `-0.03em` |
| Page Title (`h1`) | `1.75rem` (`28px`) | `600` | `1.2` | `-0.02em` |
| Section (`h2`) | `1.25rem` (`20px`) | `500` | `1.3` | `-0.015em` |
| Card Title (`h3`) | `1rem` (`16px`) | `500` | `1.4` | `0` |
| Body | `0.9375rem` (`15px`) | `400` | `1.55` | `0` |
| UI Control / Label | `0.875rem` (`14px`) | `500` | `1.4` | `0` |
| Meta / Caption | `0.75rem` (`12px`) | `400` | `1.4` | `+0.01em` |

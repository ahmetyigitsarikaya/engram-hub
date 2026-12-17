---
name: seo-growth
description: >-
  Implement technical SEO, semantic HTML5 structure, JSON-LD structured data,
  OpenGraph/Twitter cards, canonical URLs, crawlability (robots.txt/sitemap.xml),
  and Core Web Vitals optimization for public-facing web applications.
triggers:
  - seo
  - meta
  - opengraph
  - json-ld
  - sitemap
  - robots
  - core web vitals
  - schema.org
tools:
  - tools/frontend_auditor.py
priority: medium
---

# Technical SEO & Growth Engineering

Search visibility and social sharing quality are engineering deliverables, not marketing afterthoughts.

## 1. Semantic HTML & Document Hierarchy
- **Single `<h1>` per Page**: Every public route has exactly one descriptive `<h1>` reflecting the primary topic, followed by logical `<h2>` -> `<h3>` nesting without skipped levels.
- **Landmarks**: Structure pages with `<header>`, `<nav>`, `<main>`, `<article>`/`<section>`, and `<footer>`. Never build primary navigation or buttons out of clickable `<div>` elements.
- **Clean Crawlability**: Provide deterministic `<link rel="canonical">`, valid `robots.txt`, dynamic `sitemap.xml` (only indexable `200 OK` canonical URLs), and `hreflang` alternates for multi-language sites (e.g., `tr` / `en`).

## 2. Metadata, Social Cards & JSON-LD
- **Title & Description**: Unique `<title>` (`50–60` chars) and `<meta name="description">` (`140–160` chars) per route.
- **OpenGraph & Twitter**: Include `og:title`, `og:description`, `og:type`, `og:url`, `og:image` (`1200x630`, absolute HTTPS URL), and `twitter:card="summary_large_image"`.
- **Structured Data**: Embed valid `<script type="application/ld+json">` matching the page entity (`Organization`, `WebSite`, `Article`, `Product`, `SoftwareApplication`, `FAQPage`, `BreadcrumbList`). See [templates/json-ld-schemas.json](./templates/json-ld-schemas.json).

## 3. Core Web Vitals (CWV) Gates
- **LCP (`<= 2.5s`)**: Preload hero image (`fetchpriority="high"`), serve AVIF/WebP with explicit `width`/`height`, inline critical CSS.
- **CLS (`<= 0.1`)**: Always reserve explicit dimensions / `aspect-ratio` on images, videos, embeds, and font fallbacks (`font-display: swap`).
- **INP (`<= 200ms`)**: Avoid blocking main-thread hydration; defer non-critical third-party scripts.

## 4. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** ship duplicate `<title>` or missing `<meta name="description">` across public routes.
- **NEVER** render core indexable content exclusively behind client-side `useEffect` spinners without SSR/SSG/prerendering.
- **NEVER** use `noindex` accidentally in production layouts or include `404`/redirect URLs in `sitemap.xml`.
- **NEVER** stuff keywords or fabricate schema.org ratings/reviews not visibly displayed on the page.

## 5. Memory Usage (`agent-brain`)
- Reuse verified JSON-LD builders and metadata factories stored in `frontend_pattern` / `snippet`.

## 6. Pre-Delivery Verification Checklist
- [ ] Every public page has unique `<title>`, `<meta name="description">`, canonical URL, and OG/Twitter tags.
- [ ] Exactly one `<h1>`, valid heading hierarchy, and descriptive `alt` on every content `<img>`.
- [ ] JSON-LD parses cleanly as valid JSON and reflects visible page content.
- [ ] `robots.txt` and `sitemap.xml` verified.

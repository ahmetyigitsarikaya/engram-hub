---
name: humanizer-copy
description: >-
  Eliminate robotic, cliché, and AI-sounding language from UI microcopy,
  headlines, empty states, error messages, and technical documentation.
  Produces plain, specific, reader-first copy in Turkish or English.
triggers:
  - copy
  - microcopy
  - headline
  - empty state
  - error message
  - readme
  - humanize
  - wording
tools:
  - tools/frontend_auditor.py
priority: high
---

# Humanizer Copy — Natural UI & Technical Writing

Write for a real person trying to finish a task. Cut throat-clearing, marketing hype, and synthetic drama. State what something does, what went wrong, or what the user should do next.

## 1. Core Writing Rules
- **Lead with the concrete fact**: Replace *"We're thrilled to unveil a seamless new way to manage your subscription"* with *"You can now pause your subscription for up to three months."*
- **Context-First Titles**: Name the view or timeframe (`Invoices — October 2026`), never generic greetings (`Welcome back, Alex! 👋`).
- **Actionable Empty States**: State what belongs here and offer one direct action (`No API keys yet. Create a key to authenticate requests.`).
- **Honest, Recoverable Error Messages**: State what failed, why (without leaking stack internals), and the exact next step (`Could not save changes — the server timed out. Try again.`).
- **Protect Accuracy**: Never alter direct quotations, code identifiers, version numbers, dates, metrics, or legal/license terms during a prose cleanup.

## 2. Structural & Punctuation Discipline
- **Short Labels**: `Search`, not `Search anything...`. `Save changes`, not `Save your changes now!`.
- **No Exclamation Spam**: Avoid `!` in standard UI controls, labels, and technical docs; never use `!!`.
- **No Trailing Periods on Labels**: Headings, buttons, nav items, and short captions omit trailing periods. Multi-sentence helper text keeps them.
- **Specific Comparisons**: Write `+12% vs last month`, never vague `+12%`.

See [references/banned-patterns.md](./references/banned-patterns.md) for the full list of AI-tell vocabulary and sentence structures to eliminate.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** use hype buzzwords: *delve, elevate, supercharge, seamless/seamlessly, unlock, unleash, revolutionize, game-changer, cutting-edge, next-gen, empower, all-in-one, magic, AI-powered (as filler)*.
- **NEVER** use Turkish AI-slop equivalents: *"dijital dünyada", "devrim niteliğinde", "kusursuz bir deneyim", "sınırları zorlayan", "gücünü keşfedin", "tek tıkla harikalar yaratın"*.
- **NEVER** use staged *"It's not just X — it's Y"* contrasts when nobody argued for X.
- **NEVER** append preachy one-line closers (*"That's the real win."*, *"Ultimately, this matters because..."*).
- **NEVER** fabricate social proof (*"Trusted by 10,000+ teams"*, *"10x faster"*) unless verified by the user.

## 4. Memory Usage (`agent-brain`)
- Recall brand voice or product terminology from `preference` memories so copy stays consistent across pages and repos.

## 5. Pre-Delivery Verification Checklist
- [ ] Zero banned EN/TR hype buzzwords in UI strings, headings, or docs.
- [ ] Every empty state and error message tells the user what happened and how to proceed.
- [ ] Zero decorative emojis in button labels, headings, or navigation items.
- [ ] Every sentence read aloud sounds like an engineer or product designer, not a pitch deck.

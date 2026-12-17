---
name: tech-writing-docs
description: >-
  Author clear, factual, reader-first technical documentation including open
  source READMEs, quick-start guides, architecture overviews, API references,
  and changelogs without marketing hype or stale examples.
triggers:
  - readme
  - docs
  - documentation
  - installation guide
  - api guide
  - changelog
  - contributing
tools:
  - memory:search_memory
priority: medium
---

# Technical Writing & Engineering Documentation

Good documentation gets a developer from zero to a working command in under two minutes and stays honest about what exists in the repository.

## 1. Reader-First Structure (Diátaxis Model)
Separate documentation by reader intent:
- **Quick Start / Tutorials**: Minimal copy-pasteable commands that succeed from a clean machine, stating exact prerequisites (Python/Node version, OS notes).
- **How-To Guides**: Task-focused recipes solving one concrete problem (`How to publish a skill via PR`).
- **Reference**: Accurate tables of CLI flags, config keys, environment variables, and API endpoints—always synced with real source code.
- **Explanation / Architecture**: Why the system is designed this way, trade-offs, and a concise Mermaid diagram depicting only real components.

## 2. Accuracy & Clarity Rules
- **Verify Every Command**: Never write a CLI flag, file path, or code snippet that hasn't been checked against the actual codebase.
- **Lead with Concrete Facts**: Open READMEs with one plain sentence stating what the software does and who it is for. Pair with `humanizer-copy` to keep prose direct and free of buzzwords.
- **Honest Badges & Metadata**: Use badges only for real verified facts (version, license, runtime, CI status)—never fabricated download counts or fake star counters.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** document planned or unbuilt features as if they already exist.
- **NEVER** open technical docs with *"In today's rapidly evolving landscape..."* or *"Revolutionary next-gen AI-powered..."*.
- **NEVER** leave broken relative links or outdated CLI examples after a refactor.

## 4. Verification Commands
```bash
# Verify every referenced local file path and CLI --help output matches README examples
```

## 5. Pre-Delivery Checklist
- [ ] Every file path, command, flag, and count in docs verified against actual disk state.
- [ ] Zero hype buzzwords, fake metrics, or broken links.
- [ ] Quick-start path is copy-pasteable and states prerequisites explicitly.

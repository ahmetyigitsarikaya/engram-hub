---
name: software-architecture-adr
description: >-
  Guide high-leverage architectural decisions including modular monolith vs
  microservices, bounded context boundaries, event-driven flows, Mermaid/C4
  diagrams, and concise Architecture Decision Records (ADRs).
triggers:
  - adr
  - architecture decision
  - modular monolith
  - microservice
  - bounded context
  - event driven
  - c4 diagram
  - system design
tools:
  - tools/architecture_dep_auditor.py
  - memory:save_memory
  - memory:search_memory
priority: high
---

# Software Architecture & ADR Craft

Start with the simplest architecture that enforces clean module boundaries. Complexity added prematurely is permanent tax.

## 1. Modular Monolith First & Bounded Contexts
- **Default to Modular Monolith**: Prefer a single deployable unit with strict internal module boundaries (no cross-module DB table sharing, explicit public service interfaces) until independent scaling, team autonomy, or runtime isolation genuinely justifies extracting a microservice.
- **Enforce Dependency Direction**: Domain/core modules must NEVER import HTTP transport, UI, or vendor SDK adapters (Dependency Inversion). Audit with `tools/architecture_dep_auditor.py` to prevent circular dependencies and god modules.
- **Event-Driven Boundaries**: Use the Transactional Outbox pattern when publishing domain events alongside DB writes so dual-write inconsistency cannot occur; design every consumer to be idempotent.

## 2. Architecture Decision Records (ADRs) & C4 Diagrams
- **Record Every Hard-to-Reverse Choice**: Write a short, numbered ADR (`docs/adr/0001-title.md`) whenever choosing a database engine, auth model, IPC protocol, or major boundary shift. See [templates/adr-template.md](./templates/adr-template.md).
- **Visual Clarity**: Pair system overviews with a focused Mermaid `flowchart` or C4 Context/Container diagram showing real components and trust boundaries—never decorative boxes.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** split into microservices for a solo/small team without proven scaling or isolation needs (creates distributed-monolith latency and failure modes).
- **NEVER** allow circular imports between feature modules (`moduleA -> moduleB -> moduleA`).
- **NEVER** make undocumented "implicit" architectural changes without recording rationale and trade-offs.

## 4. Verification Commands
```bash
python tools/architecture_dep_auditor.py . --fail-on high
```

## 5. Pre-Delivery Checklist
- [ ] Module dependency graph has `0` circular imports and clean layering.
- [ ] Major trade-offs captured in an ADR and persisted in `agent-brain` (`category="architecture"`).
- [ ] Diagram accurately matches real files and boundaries in the repository.

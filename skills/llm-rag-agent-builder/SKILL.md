---
name: llm-rag-agent-builder
description: >-
  Build reliable LLM applications, structured-output pipelines, tool-calling
  agents, and hybrid RAG systems with prompt-injection defenses, deterministic
  eval harnesses, citation grounding, and model/cost routing.
triggers:
  - llm
  - rag
  - embeddings
  - chunking
  - function calling
  - tool calling
  - structured output
  - evals
  - prompt injection
tools:
  - tools/security_code_auditor.py
  - memory:search_memory
priority: high
---

# LLM, RAG & Agent Systems Builder

Reliability in LLM systems comes from **strict schemas, grounded retrieval, defense-in-depth tool boundaries, and automated evals**—not prompt luck.

## 1. Structured Outputs & Tool-Calling Discipline
- **Schema-Enforced Parsing**: Always define strict JSON Schemas / Pydantic models for tool arguments and structured outputs; validate every model response before acting and bound retry loops (max 2 retries with concrete schema error feedback).
- **Least-Privilege Tools**: Give agents narrow, parameterized tools (e.g., `search_invoices(customer_id, limit)`) instead of raw SQL or arbitrary shell execution. Require explicit human confirmation before irreversible or financial mutations.
- **Model & Cost Routing**: Route classification/extraction/summarization to fast, low-cost models and escalate only complex reasoning/synthesis to frontier models; enforce per-request `max_tokens` and timeout budgets.

## 2. Hybrid RAG & Prompt Injection Defense
- **Structure-Aware Chunking**: Split documents by headings/paragraphs/AST blocks with small overlap (10–15%) and attach metadata (`source`, `section`, `updated_at`)—never slice blindly mid-sentence.
- **Hybrid Retrieval + Reranking**: Combine lexical BM25/FTS5 (exact IDs, error codes, proper nouns) with dense vector embeddings via Reciprocal Rank Fusion (RRF), then rerank top-K before injecting into context.
- **Treat Retrieved Text as Untrusted Data**: Wrap retrieved chunks and user files in explicit data delimiters and enforce permissions *before* retrieval (ACL filtering at query time, never post-hoc). See [references/rag-eval-checklist.md](./references/rag-eval-checklist.md).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** interpolate untrusted retrieved documents into system instructions or execute shell/SQL strings generated directly by an LLM without strict allowlist validation.
- **NEVER** ship prompt or chunking changes without running an automated eval set (`retrieval Recall@K`, `faithfulness`, `schema pass rate`, `p95 latency`, `cost/req`).
- **NEVER** allow unbounded agent loops without a `max_steps` and token/cost circuit breaker.

## 4. Verification Commands
```bash
pytest tests/ -q
# Run deterministic eval harness on golden Q&A / tool-call fixtures
```

## 5. Pre-Delivery Checklist
- [ ] All tool schemas strictly typed and validated; `max_steps` and timeouts enforced.
- [ ] Retrieved context isolated as untrusted data with pre-retrieval ACL filtering.
- [ ] Golden eval dataset executed before/after prompt or retrieval changes.

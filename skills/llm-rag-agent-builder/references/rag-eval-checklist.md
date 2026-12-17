# RAG & Agent Evaluation Checklist

1. **Retrieval Quality**: Measure `Recall@5` and `MRR` on 30–100 real domain queries (including exact identifiers and typos).
2. **Groundedness / Faithfulness**: Verify answers cite retrieved chunks and refuse cleanly ("not found in sources") when evidence is absent.
3. **Adversarial Prompt Injection**: Include synthetic red-team fixtures testing instruction-override, system-prompt exfiltration, and unauthorized `delete_all` tool calls, asserting zero unintended invocations.
4. **Budget Guardrails**: Log input/output tokens, model tier, and p95 latency per trace.

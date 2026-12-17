# VRAM & Quantization Budget Quick Reference

| Precision | Bytes / Param | 7B Model Weights (approx) | Recommended Use |
| :--- | :---: | :---: | :--- |
| FP32 | 4 B | ~28 GB | Master weights / small models |
| BF16 / FP16 | 2 B | ~14 GB | Standard training & fast inference |
| INT8 (LLM.int8) | 1 B | ~7.5 GB | Serving with minimal quality drop |
| NF4 / Q4_K_M | ~0.55 B | ~4.2 GB | Local consumer GPU inference & QLoRA |

- Add ~20–30% overhead for KV cache, activations, and CUDA context.

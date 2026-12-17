---
name: ai-ml-engineering
description: >-
  Engineer reproducible PyTorch training and inference pipelines with explicit
  VRAM/quantization budgeting, LoRA/QLoRA fine-tuning hygiene, deterministic
  seeding, audio/vision/NLP batching, and rigorous offline evaluation metrics.
triggers:
  - pytorch
  - vram
  - quantization
  - lora
  - qlora
  - training
  - inference
  - ml
  - whisper
  - vision
tools:
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# AI / ML Engineering (PyTorch, VRAM, Quantization & Inference)

Treat ML code as deterministic systems engineering: budget memory before running, separate data splits cleanly, and verify every model change against a fixed evaluation suite.

## 1. Reproducibility & Data Hygiene
- **Deterministic Runs**: Seed `random`, `numpy`, `torch.manual_seed`, and CUDA generators; log exact config (`yaml`/`json`), dataset hash, model checkpoint SHA, and library versions per experiment.
- **Zero Data Leakage**: Fit scalers, tokenizers, and augmentations strictly on the training split; deduplicate near-identical samples across train/val/test boundaries.
- **Safe Checkpoint Loading**: Always use `torch.load(..., weights_only=True)` or `safetensors`—never unpickle untrusted `.pt`/`.pkl` checkpoints.

## 2. VRAM Budgeting, Quantization & Inference
- **Memory Discipline**: Wrap all inference and evaluation in `with torch.inference_mode():` (faster and leaner than `no_grad()`). Use `bf16`/`fp16` mixed precision (`torch.amp.autocast`), gradient checkpointing, and `LoRA`/`QLoRA` (NF4 + double quant) when GPU VRAM is bounded. See [references/vram-quantization.md](./references/vram-quantization.md).
- **Avoid OOM Crashes**: Explicitly `del` intermediate tensors when switching models, clear CUDA cache only at phase boundaries (`torch.cuda.empty_cache()`), and use dynamic batching with max-token/max-pixel caps.
- **Audio / Vision / NLP Pipelines**: Pre-decode/resample on CPU DataLoader workers (`num_workers > 0`, `pin_memory=True`) so the GPU never starves waiting for disk I/O.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** call `torch.load(path)` without `weights_only=True` on external weights (arbitrary code execution risk).
- **NEVER** forget `model.eval()` and `torch.inference_mode()` during validation/serving (corrupts BatchNorm/Dropout and wastes VRAM on autograd graphs).
- **NEVER** accumulate loss tensors with grad history (`total_loss += loss` -> use `loss.detach().item()`).
- **NEVER** evaluate a model on examples it saw during training or tuning.

## 4. Verification Commands
```bash
python -c "import torch; print(torch.__version__, 'cuda:', torch.cuda.is_available())"
pytest -q
```

## 5. Pre-Delivery Checklist
- [ ] `safetensors` or `weights_only=True` enforced for all weight loading.
- [ ] `model.eval()` + `torch.inference_mode()` verified on all inference paths; no grad-graph memory leaks.
- [ ] Evaluation metric baseline and delta recorded reproducibly.

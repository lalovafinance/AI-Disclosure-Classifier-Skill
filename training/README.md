# Distilled Student Training Workspace (`Qwen/Qwen3.5-2B` unquantized `bf16`)

This workspace trains a fast, single-forward-pass **multi-head student classifier** distilled from the
`ai-disclosure-classifier` skill (v0.6), designed to score tens of thousands of 10-K filings locally on a
12 GB GPU (e.g., RTX 4070 Ti) and feed directly into `../ai-disclosure-classifier/scripts/company_measures.py`.

## Architecture Overview

- **Backbone (`model/backbone.py`):** Loads `Qwen/Qwen3.5-2B` in pure `bfloat16` (no quantization), extracts the pure
  text backbone (`Qwen3_5TextModel`), drops the unused vision tower to save VRAM, and applies LoRA to both full
  Gated Attention (`q/k/v/o_proj`), Gated DeltaNet (`in_proj_*/out_proj`), and MLP layers.
- **Target-Span Pooling + Cascaded Heads (`model/heads.py`):** Pools specifically over the `[TARGET]` token span
  (enforcing Critical Rule 1) concatenated with the `[CLASSIFY]` end token, predicts Step 2 answers (`owner`, `timing`,
  `kind`) and Step 4 (`concrete`), and feeds Step 2 logits into the Step 3 `probs` head.
- **Multi-Task Distillation Loss (`training/losses.py`):**
  1. Soft-target KL divergence on the 6-class teacher `probs`
  2. Cross-entropy / BCE on `owner`, `timing`, `kind`, and `concrete`
  3. Differentiable Step-3 rule-consistency penalty aligning `(owner, timing, kind)` with `probs`
  4. **Train-only `why` rationale distillation** (appended strictly after `cls_index`, zero causal leakage, dropped at inference)
- **Post-hoc Calibration (`training/calibration.py`):** Fits scalar temperatures on `select` to minimize NLL/Brier score.

## Folder Layout

```text
training/
├── environment.yml                      # Conda env (Python 3.11, PyTorch CUDA, transformers>=5, peft, anthropic)
├── pyproject.toml                       # Editable package metadata (`ai-disclosure-student`)
├── configs/
│   └── qwen3_5_2b_bf16.yaml             # Unquantized bf16 LoRA config for 12 GB VRAM
├── src/ai_disclosure_student/
│   ├── schema.py                        # Canonical enums & SKILL.md Step-3 consistency table
│   ├── config.py                        # Typed YAML config loader
│   ├── data/                            # Prompt formatting, target-span masks, Dataset/Collator, group splits
│   ├── model/                           # Backbone loader, multi-task heads, AIDisclosureStudent nn.Module
│   ├── training/                        # Distillation losses, calibration, validation.md metrics, Trainer
│   ├── teacher/                         # Anthropic Message Batches API labeler with prompt caching
│   └── inference/                       # Fast head-only predictor + uncertainty export
├── scripts/
│   ├── prepare_data.py                  # Build company-grouped train/select/test JSONL splits
│   ├── label_with_teacher.py            # Submit/collect teacher batch jobs via Anthropic API
│   ├── train.py                         # Train + calibrate + evaluate student
│   └── predict.py                       # Score build_records.py JSONL -> company_measures.py labels.jsonl
└── tests/
    └── test_training_components.py      # Fast CPU unit tests (no HF download required)
```

## 1. Environment Setup

```powershell
cd training
conda env create -f environment.yml
conda activate ai-disclosure-student
pytest tests/
```

> If `nvidia-smi` reports CUDA 12.8+, you can change `cu126` to `cu128` in `environment.yml`.

## 2. Smoke-Test Immediately on Existing 50-Filing Eval Data

Bootstrap a company-grouped split from the repo's existing blinded judge labels (`../evals/*/judge.json`) at \$0 cost:

```powershell
python scripts/prepare_data.py --evals-dir ../evals --out-dir data
python scripts/train.py --config configs/qwen3_5_2b_bf16.yaml
```

## 3. Scale Up with Teacher Distillation (Recommended for Production)

Recommended teacher based on `../evals/POOLED_REPORT.md` & `SKILL_VS_NO_SKILL.md`:
- **Primary teacher:** pinned **Claude Sonnet** snapshot (`--model claude-sonnet-4-6` or latest dated Sonnet on your account) via the Message Batches API with prompt caching on `SKILL.md` + `examples.md`.
- **Gold eval / hard-case judge:** **Claude Opus** (high effort) on held-out `select`/`test` benchmarks.

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."

# 1) Submit unlabeled records built with ../ai-disclosure-classifier/scripts/build_records.py
python scripts/label_with_teacher.py submit `
    --records unlabeled_10k_records.jsonl `
    --skill-dir ../ai-disclosure-classifier `
    --model claude-sonnet-4-6

# 2) Once the batch completes, collect & validate labels
python scripts/label_with_teacher.py collect `
    --batch-id msgbatch_... `
    --records unlabeled_10k_records.jsonl `
    --out teacher_labels.jsonl `
    --rejected-out teacher_rejected.jsonl

# 3) Build company-grouped splits and train
python scripts/prepare_data.py `
    --inputs unlabeled_10k_records.jsonl `
    --labels teacher_labels.jsonl `
    --out-dir data
python scripts/train.py --config configs/qwen3_5_2b_bf16.yaml
```

## 4. Run Local Inference & Compute Company Measures

```powershell
python scripts/predict.py `
    --checkpoint runs/qwen3_5_2b_bf16/best_checkpoint `
    --records records.jsonl `
    --out labels.jsonl `
    --uncertain-out uncertain_for_teacher.jsonl

python ../ai-disclosure-classifier/scripts/company_measures.py add labels.jsonl `
    --meta records.meta.jsonl `
    --words records.words.json `
    --cik 1000228 --company "Henry Schein" --report-date 2025-12-27 `
    --out measures.csv
```

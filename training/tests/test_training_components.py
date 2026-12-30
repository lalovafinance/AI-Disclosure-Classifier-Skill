"""Unit tests for the training workspace (runs locally on CPU without downloading HF weights)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List

import numpy as np
import torch
import torch.nn as nn

from ai_disclosure_student.config import LossConfig, load_config
from ai_disclosure_student.data import ClassificationBatchCollator, DisclosureRecordDataset, encode_record
from ai_disclosure_student.data.prepare_evals import group_stratified_split
from ai_disclosure_student.model.classifier import AIDisclosureStudent
from ai_disclosure_student.schema import CLASSES, build_rule_mapping_tensor, implied_class, is_rule_consistent
from ai_disclosure_student.teacher.batch_label import build_system_prompt, validate_teacher_output
from ai_disclosure_student.training.calibration import fit_temperature_calibration
from ai_disclosure_student.training.losses import DisclosureDistillationLoss
from ai_disclosure_student.training.metrics import compute_eval_metrics


class TinyTokenizer:
    """Minimal whitespace tokenizer for deterministic unit tests."""

    pad_token_id = 0
    eos_token_id = 2
    vocab_size = 64

    def encode(self, text: str, add_special_tokens: bool = True) -> List[int]:
        ids = [(abs(hash(tok)) % (self.vocab_size - 4)) + 3 for tok in text.split()]
        if add_special_tokens:
            return [1] + ids
        return ids


@dataclass
class _DummyOut:
    last_hidden_state: torch.Tensor


class TinyCausalBackbone(nn.Module):
    def __init__(self, vocab_size: int = 64, hidden_size: int = 32) -> None:
        super().__init__()
        self.embed = nn.Embedding(vocab_size, hidden_size)
        self.proj = nn.Linear(hidden_size, hidden_size)

    def forward(self, input_ids, attention_mask=None, use_cache=False, return_dict=True):
        return _DummyOut(last_hidden_state=self.proj(self.embed(input_ids)))


def test_schema_step3_rules_and_tensor() -> None:
    assert implied_class("firm", "now", "use") == "Current"
    assert implied_class("firm", "now", "sell") == "Current"
    assert implied_class("firm", "planned", "build") == "Plan"
    assert implied_class("customers", "now", "demand") == "Demand"
    assert implied_class("firm", "hypothetical", "threat") == "Risk"
    assert implied_class("others", "none", "regulation") == "Risk"
    assert implied_class("none", "none", "general") == "Generic"
    assert implied_class("none", "none", "not_ai") == "NotAI"
    assert is_rule_consistent("firm", "now", "invest", "Current")
    assert not is_rule_consistent("firm", "planned", "use", "Current")

    table = build_rule_mapping_tensor()
    assert table.shape == (4, 4, 9, 6)
    assert torch.allclose(table.sum(dim=-1), torch.ones((4, 4, 9)))


def test_formatting_target_span_and_causal_why_safety() -> None:
    tok = TinyTokenizer()
    rec = {
        "id": "demo-1-001",
        "subheading": "Products",
        "prev": "We offer cloud software.",
        "target": "We use machine learning to price policies.",
        "next": "Customers renew annually.",
        "why": '"We use machine learning" asserts current use.',
    }
    enc_infer = encode_record(rec, tok, max_input_length=128, include_why=False)
    enc_train = encode_record(rec, tok, max_input_length=128, include_why=True, max_why_length=24)

    assert sum(enc_infer.target_mask) > 0
    # cls_index must stay strictly at the end of the prompt (before appended `why` tokens).
    assert enc_train.cls_index == enc_infer.cls_index
    assert enc_train.input_ids[: enc_train.cls_index + 1] == enc_infer.input_ids
    assert enc_train.why_labels is not None
    assert all(v == -100 for v in enc_train.why_labels[: enc_train.cls_index + 1])
    assert any(v != -100 for v in enc_train.why_labels[enc_train.cls_index + 1 :])


def test_end_to_end_forward_backward_and_losses() -> None:
    tok = TinyTokenizer()
    sample = [
        {
            "id": "a-1-001",
            "subheading": "AI",
            "prev": "Context.",
            "target": "We deployed an AI assistant to 3,000 agents.",
            "next": "More context.",
            "owner": "firm",
            "timing": "now",
            "kind": "use",
            "label": "Current",
            "concrete": True,
            "probs": {"Current": 0.94, "Plan": 0.03, "Demand": 0.0, "Risk": 0.0, "Generic": 0.03, "NotAI": 0.0},
            "why": '"deployed an AI assistant" asserts current concrete use',
        },
        {
            "id": "a-1a-002",
            "subheading": "Risks",
            "prev": "Context.",
            "target": "Our use of AI may expose us to liability.",
            "next": "More context.",
            "owner": "firm",
            "timing": "hypothetical",
            "kind": "threat",
            "label": "Risk",
            "concrete": False,
            "probs": {"Current": 0.05, "Plan": 0.0, "Demand": 0.0, "Risk": 0.92, "Generic": 0.03, "NotAI": 0.0},
            "why": '"may expose us to liability" asserts risk',
        },
    ]

    ds = DisclosureRecordDataset(sample, tokenizer=tok, max_input_length=128, include_why=True, max_why_length=24)
    batch = ClassificationBatchCollator(pad_token_id=tok.pad_token_id)([ds[0], ds[1]])

    backbone = TinyCausalBackbone(vocab_size=tok.vocab_size, hidden_size=32)
    lm_head = nn.Linear(32, tok.vocab_size, bias=False)
    for p in lm_head.parameters():
        p.requires_grad = False

    student = AIDisclosureStudent(backbone=backbone, hidden_size=32, head_hidden_dim=24, lm_head=lm_head)
    criterion = DisclosureDistillationLoss(LossConfig(why_lm_weight=0.25, consistency_weight=0.5))

    student.train()
    out = student(
        input_ids=batch["input_ids"],
        attention_mask=batch["attention_mask"],
        target_mask=batch["target_mask"],
        cls_index=batch["cls_index"],
        why_labels=batch["why_labels"],
    )
    losses = criterion(out, batch)
    assert out.why_lm_loss is not None
    assert torch.isfinite(losses.total)
    losses.total.backward()
    assert any(p.grad is not None for p in student.heads.parameters())


def test_group_split_zero_company_leakage() -> None:
    rows = []
    for firm_i in range(12):
        cls = CLASSES[firm_i % len(CLASSES)]
        for s in range(3):
            rows.append({"id": f"firm{firm_i}-1-{s:03d}", "group_id": f"firm{firm_i}", "label": cls})

    tr, sel, te = group_stratified_split(rows, train_ratio=0.6, select_ratio=0.2, seed=42)
    g_tr = {r["group_id"] for r in tr}
    g_sel = {r["group_id"] for r in sel}
    g_te = {r["group_id"] for r in te}
    assert g_tr.isdisjoint(g_sel)
    assert g_tr.isdisjoint(g_te)
    assert g_sel.isdisjoint(g_te)
    assert len(tr) + len(sel) + len(te) == len(rows)


def test_calibration_and_metrics() -> None:
    torch.manual_seed(0)
    target_probs = torch.tensor([[0.8, 0.1, 0.0, 0.05, 0.05, 0.0]] * 20)
    # Deliberately overconfident logits -> temperature > 1 should reduce NLL & Brier.
    overconfident_logits = torch.tensor([[6.0, 1.0, -3.0, 0.0, 0.0, -3.0]] * 20)
    conc_logits = torch.tensor([4.0] * 10 + [-4.0] * 10)
    conc_targets = torch.tensor([1.0] * 9 + [0.0] + [0.0] * 9 + [1.0])

    cal = fit_temperature_calibration(overconfident_logits, target_probs, conc_logits, conc_targets)
    assert cal.probs_temperature > 1.0
    assert cal.probs_nll_after < cal.probs_nll_before
    assert cal.probs_brier_after < cal.probs_brier_before

    summary = compute_eval_metrics(
        pred_probs=np.array([[0.9, 0.1, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.9, 0.1, 0.0]]),
        target_probs=np.array([[0.9, 0.1, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.9, 0.1, 0.0]]),
        true_label_idx=np.array([0, 3]),
        pred_owner_idx=np.array([0, 0]),
        true_owner_idx=np.array([0, 0]),
        pred_timing_idx=np.array([0, 2]),
        true_timing_idx=np.array([0, 2]),
        pred_kind_idx=np.array([0, 5]),
        true_kind_idx=np.array([0, 5]),
        pred_concrete_prob=np.array([0.9, 0.1]),
        true_concrete=np.array([1.0, 0.0]),
    )
    assert summary.accuracy == 1.0
    assert summary.rule_consistency_rate == 1.0


def test_config_and_teacher_validator() -> None:
    training_root = Path(__file__).resolve().parents[1]
    cfg = load_config(training_root / "configs" / "qwen3_5_2b_bf16.yaml")
    assert cfg.model.name_or_path == "Qwen/Qwen3.5-2B"
    assert cfg.model.dtype == "bfloat16"

    skill_dir = training_root.parent / "ai-disclosure-classifier"
    if (skill_dir / "SKILL.md").exists():
        prompt = build_system_prompt(skill_dir)
        assert "Close calls: fixed answers" in prompt
        assert "Worked Examples" in prompt

    ok, err = validate_teacher_output(
        {
            "id": "x-1-001",
            "owner": "firm",
            "timing": "now",
            "kind": "use",
            "label": "Current",
            "concrete": True,
            "probs": {"Current": 0.92, "Plan": 0.05, "Demand": 0.0, "Risk": 0.0, "Generic": 0.03, "NotAI": 0.0},
            "why": '"we use AI" asserts use',
        },
        expected_ids={"x-1-001"},
    )
    assert ok, err

    bad, _ = validate_teacher_output(
        {
            "id": "x-1-001",
            "owner": "firm",
            "timing": "planned",
            "kind": "use",
            "label": "Current",  # Contradicts timing=planned!
            "concrete": False,
            "probs": {"Current": 0.90, "Plan": 0.10, "Demand": 0.0, "Risk": 0.0, "Generic": 0.0, "NotAI": 0.0},
            "why": "bad",
        },
        expected_ids={"x-1-001"},
    )
    assert not bad

"""Evaluation metrics aligned with references/validation.md quality bars."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List

import numpy as np
from sklearn.metrics import f1_score, precision_recall_fscore_support

from ..schema import CLASSES, KINDS, OWNERS, TIMINGS, is_rule_consistent


@dataclass
class EvalSummary:
    n_samples: int
    accuracy: float
    macro_f1: float
    current_precision: float
    current_recall: float
    current_f1: float
    per_class_f1: Dict[str, float]
    owner_accuracy: float
    timing_accuracy: float
    kind_accuracy: float
    concrete_accuracy: float
    rule_consistency_rate: float
    probs_brier: float
    selection_score: float

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _masked_accuracy(preds: np.ndarray, targets: np.ndarray, ignore_value: int = -100) -> float:
    mask = targets != ignore_value
    if not np.any(mask):
        return float("nan")
    return float(np.mean(preds[mask] == targets[mask]))


def compute_eval_metrics(
    pred_probs: np.ndarray,
    target_probs: np.ndarray,
    true_label_idx: np.ndarray,
    pred_owner_idx: np.ndarray,
    true_owner_idx: np.ndarray,
    pred_timing_idx: np.ndarray,
    true_timing_idx: np.ndarray,
    pred_kind_idx: np.ndarray,
    true_kind_idx: np.ndarray,
    pred_concrete_prob: np.ndarray,
    true_concrete: np.ndarray,
) -> EvalSummary:
    """Compute sentence-level quality bars, Step-2 accuracy, consistency rate, and Brier score."""
    pred_label_idx = np.argmax(pred_probs, axis=-1)
    accuracy = float(np.mean(pred_label_idx == true_label_idx))

    all_labels: List[int] = list(range(len(CLASSES)))
    precision, recall, f1, support = precision_recall_fscore_support(
        true_label_idx,
        pred_label_idx,
        labels=all_labels,
        zero_division=0.0,
    )
    per_class_f1 = {cls: float(f1[i]) for i, cls in enumerate(CLASSES)}

    present = [i for i in all_labels if support[i] > 0]
    macro_f1 = float(f1_score(true_label_idx, pred_label_idx, labels=present, average="macro", zero_division=0.0))

    cur_idx = CLASSES.index("Current")
    cur_p = float(precision[cur_idx])
    cur_r = float(recall[cur_idx])
    cur_f1 = float(f1[cur_idx])

    owner_acc = _masked_accuracy(pred_owner_idx, true_owner_idx, ignore_value=-100)
    timing_acc = _masked_accuracy(pred_timing_idx, true_timing_idx, ignore_value=-100)
    kind_acc = _masked_accuracy(pred_kind_idx, true_kind_idx, ignore_value=-100)

    conc_mask = true_concrete >= 0.0
    if np.any(conc_mask):
        conc_acc = float(np.mean((pred_concrete_prob[conc_mask] >= 0.5) == (true_concrete[conc_mask] >= 0.5)))
    else:
        conc_acc = float("nan")

    consistent_flags = [
        is_rule_consistent(OWNERS[o], TIMINGS[t], KINDS[k], CLASSES[c])
        for o, t, k, c in zip(pred_owner_idx, pred_timing_idx, pred_kind_idx, pred_label_idx)
    ]
    consistency_rate = float(np.mean(consistent_flags)) if consistent_flags else 1.0
    probs_brier = float(np.mean(np.sum((pred_probs - target_probs) ** 2, axis=-1)))

    # Mirrors validation.md §4: Current counts twice + consistency bonus.
    selection_score = (macro_f1 + cur_f1) / 2.0 - 0.1 * (1.0 - consistency_rate)

    return EvalSummary(
        n_samples=int(len(true_label_idx)),
        accuracy=accuracy,
        macro_f1=macro_f1,
        current_precision=cur_p,
        current_recall=cur_r,
        current_f1=cur_f1,
        per_class_f1=per_class_f1,
        owner_accuracy=owner_acc,
        timing_accuracy=timing_acc,
        kind_accuracy=kind_acc,
        concrete_accuracy=conc_acc,
        rule_consistency_rate=consistency_rate,
        probs_brier=probs_brier,
        selection_score=float(selection_score),
    )

"""Post-hoc temperature scaling fitted on the `select` split for calibrated probabilities."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch
import torch.nn.functional as F
from scipy.optimize import minimize_scalar


@dataclass
class CalibrationResult:
    probs_temperature: float
    concrete_temperature: float
    probs_nll_before: float
    probs_nll_after: float
    probs_brier_before: float
    probs_brier_after: float


def _soft_nll(logits: torch.Tensor, target_probs: torch.Tensor, temperature: float) -> float:
    log_p = F.log_softmax(logits.float() / temperature, dim=-1)
    return float(-(target_probs.float() * log_p).sum(dim=-1).mean().item())


def _brier(logits: torch.Tensor, target_probs: torch.Tensor, temperature: float) -> float:
    preds = torch.softmax(logits.float() / temperature, dim=-1)
    return float(((preds - target_probs.float()) ** 2).sum(dim=-1).mean().item())


def _concrete_bce(logits: torch.Tensor, targets: torch.Tensor, temperature: float) -> float:
    valid = targets.ge(0.0)
    if not bool(valid.any()):
        return 0.0
    return float(
        F.binary_cross_entropy_with_logits(logits[valid].float() / temperature, targets[valid].float()).item()
    )


def fit_temperature_calibration(
    probs_logits: torch.Tensor,
    target_probs: torch.Tensor,
    concrete_logits: torch.Tensor,
    concrete_targets: torch.Tensor,
) -> CalibrationResult:
    """Fit scalar temperatures on validation logits (never tunes on test)."""
    probs_logits = probs_logits.detach().cpu().float()
    target_probs = target_probs.detach().cpu().float()
    concrete_logits = concrete_logits.detach().cpu().float()
    concrete_targets = concrete_targets.detach().cpu().float()

    nll_before = _soft_nll(probs_logits, target_probs, 1.0)
    brier_before = _brier(probs_logits, target_probs, 1.0)

    res_probs = minimize_scalar(
        lambda t: _soft_nll(probs_logits, target_probs, float(t)),
        bounds=(0.15, 5.0),
        method="bounded",
    )
    t_probs = float(np.clip(res_probs.x, 0.15, 5.0))

    if bool(concrete_targets.ge(0.0).any()):
        res_conc = minimize_scalar(
            lambda t: _concrete_bce(concrete_logits, concrete_targets, float(t)),
            bounds=(0.15, 5.0),
            method="bounded",
        )
        t_concrete = float(np.clip(res_conc.x, 0.15, 5.0))
    else:
        t_concrete = 1.0

    return CalibrationResult(
        probs_temperature=t_probs,
        concrete_temperature=t_concrete,
        probs_nll_before=nll_before,
        probs_nll_after=_soft_nll(probs_logits, target_probs, t_probs),
        probs_brier_before=brier_before,
        probs_brier_after=_brier(probs_logits, target_probs, t_probs),
    )

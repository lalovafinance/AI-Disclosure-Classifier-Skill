"""Multi-task distillation loss with differentiable Step-3 rule consistency."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

import torch
import torch.nn as nn
import torch.nn.functional as F

from ..config import LossConfig
from ..model.classifier import StudentForwardOutput
from ..schema import build_rule_mapping_tensor


@dataclass
class LossBreakdown:
    total: torch.Tensor
    probs_kl: torch.Tensor
    owner_ce: torch.Tensor
    timing_ce: torch.Tensor
    kind_ce: torch.Tensor
    concrete_bce: torch.Tensor
    consistency: torch.Tensor
    why_lm: torch.Tensor

    def scalars(self) -> Dict[str, float]:
        return {
            "total": float(self.total.detach().item()),
            "probs_kl": float(self.probs_kl.detach().item()),
            "owner_ce": float(self.owner_ce.detach().item()),
            "timing_ce": float(self.timing_ce.detach().item()),
            "kind_ce": float(self.kind_ce.detach().item()),
            "concrete_bce": float(self.concrete_bce.detach().item()),
            "consistency": float(self.consistency.detach().item()),
            "why_lm": float(self.why_lm.detach().item()),
        }


def _masked_ce(logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
    valid = targets.ne(-100)
    if not bool(valid.any()):
        return logits.new_zeros(())
    return F.cross_entropy(logits[valid].float(), targets[valid])


def _masked_bce(logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
    valid = targets.ge(0.0)
    if not bool(valid.any()):
        return logits.new_zeros(())
    return F.binary_cross_entropy_with_logits(logits[valid].float(), targets[valid].float())


class DisclosureDistillationLoss(nn.Module):
    """Combines soft-target KL distillation, Step 2/4 supervision, Step 3 consistency, and `why` LM loss."""

    def __init__(self, cfg: LossConfig) -> None:
        super().__init__()
        self.cfg = cfg
        self.register_buffer("rule_table", build_rule_mapping_tensor(), persistent=False)

    def _soft_probs_kl(self, probs_logits: torch.Tensor, target_probs: torch.Tensor) -> torch.Tensor:
        eps = 1e-6
        q = target_probs.float().clamp(min=eps)
        q = q / q.sum(dim=-1, keepdim=True)
        log_p = F.log_softmax(probs_logits.float(), dim=-1)
        return F.kl_div(log_p, q, reduction="batchmean")

    def _rule_consistency_loss(
        self,
        probs_logits: torch.Tensor,
        owner_logits: torch.Tensor,
        timing_logits: torch.Tensor,
        kind_logits: torch.Tensor,
    ) -> torch.Tensor:
        eps = 1e-6
        p_owner = torch.softmax(owner_logits.float(), dim=-1)
        p_timing = torch.softmax(timing_logits.float(), dim=-1)
        p_kind = torch.softmax(kind_logits.float(), dim=-1)

        # Implied class distribution from Step 2 answers via SKILL.md Step 3 lookup table.
        implied = torch.einsum(
            "bo,bt,bk,otkc->bc",
            p_owner,
            p_timing,
            p_kind,
            self.rule_table.to(device=probs_logits.device, dtype=torch.float32),
        ).clamp(min=eps)
        implied = implied / implied.sum(dim=-1, keepdim=True)

        p_student = torch.softmax(probs_logits.float(), dim=-1).clamp(min=eps)
        p_student = p_student / p_student.sum(dim=-1, keepdim=True)

        # Symmetric KL keeps Step 2 and Step 3 heads aligned without collapsing either distribution.
        kl_s_to_i = F.kl_div(p_student.log(), implied, reduction="batchmean")
        kl_i_to_s = F.kl_div(implied.log(), p_student, reduction="batchmean")
        return 0.5 * (kl_s_to_i + kl_i_to_s)

    def forward(
        self,
        outputs: StudentForwardOutput,
        batch: Dict[str, torch.Tensor],
    ) -> LossBreakdown:
        heads = outputs.heads
        probs_kl = self._soft_probs_kl(heads.probs_logits, batch["target_probs"])
        owner_ce = _masked_ce(heads.owner_logits, batch["owner_idx"])
        timing_ce = _masked_ce(heads.timing_logits, batch["timing_idx"])
        kind_ce = _masked_ce(heads.kind_logits, batch["kind_idx"])
        concrete_bce = _masked_bce(heads.concrete_logit, batch["concrete"])

        consistency = (
            self._rule_consistency_loss(
                heads.probs_logits,
                heads.owner_logits,
                heads.timing_logits,
                heads.kind_logits,
            )
            if self.cfg.consistency_weight > 0.0
            else probs_kl.new_zeros(())
        )

        why_lm: Optional[torch.Tensor] = outputs.why_lm_loss
        if why_lm is None:
            why_lm = probs_kl.new_zeros(())

        total = (
            self.cfg.probs_kl_weight * probs_kl
            + self.cfg.owner_weight * owner_ce
            + self.cfg.timing_weight * timing_ce
            + self.cfg.kind_weight * kind_ce
            + self.cfg.concrete_weight * concrete_bce
            + self.cfg.consistency_weight * consistency
            + self.cfg.why_lm_weight * why_lm
        )

        return LossBreakdown(
            total=total,
            probs_kl=probs_kl,
            owner_ce=owner_ce,
            timing_ce=timing_ce,
            kind_ce=kind_ce,
            concrete_bce=concrete_bce,
            consistency=consistency,
            why_lm=why_lm,
        )

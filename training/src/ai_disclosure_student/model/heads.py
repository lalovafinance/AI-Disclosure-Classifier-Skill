"""Target-span pooling and cascaded multi-task classification heads."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import torch
import torch.nn as nn

from ..schema import CLASSES, KINDS, OWNERS, TIMINGS


@dataclass
class HeadOutputs:
    probs_logits: torch.Tensor     # [B, 6]
    owner_logits: torch.Tensor     # [B, 4]
    timing_logits: torch.Tensor    # [B, 4]
    kind_logits: torch.Tensor      # [B, 9]
    concrete_logit: torch.Tensor   # [B]

    def as_dict(self) -> Dict[str, torch.Tensor]:
        return {
            "probs_logits": self.probs_logits,
            "owner_logits": self.owner_logits,
            "timing_logits": self.timing_logits,
            "kind_logits": self.kind_logits,
            "concrete_logit": self.concrete_logit,
        }


class MultiTaskDisclosureHeads(nn.Module):
    """Pools [TARGET] span + [CLASSIFY] end token, predicts Step 2 answers, then cascades into Step 3 probs."""

    def __init__(self, hidden_size: int, head_hidden_dim: int = 512, dropout: float = 0.1) -> None:
        super().__init__()
        self.hidden_size = hidden_size
        self.head_hidden_dim = head_hidden_dim

        # Concatenate target-span mean pool and full-context end-token pool -> [B, 2H].
        self.trunk = nn.Sequential(
            nn.LayerNorm(hidden_size * 2),
            nn.Dropout(dropout),
            nn.Linear(hidden_size * 2, head_hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.LayerNorm(head_hidden_dim),
        )

        # Step 2 + Step 4 heads.
        self.owner_head = nn.Linear(head_hidden_dim, len(OWNERS))
        self.timing_head = nn.Linear(head_hidden_dim, len(TIMINGS))
        self.kind_head = nn.Linear(head_hidden_dim, len(KINDS))
        self.concrete_head = nn.Linear(head_hidden_dim, 1)

        # Step 3 cascaded head: sees shared trunk + Step 2 logits directly.
        step2_dim = len(OWNERS) + len(TIMINGS) + len(KINDS)
        self.probs_head = nn.Sequential(
            nn.Linear(head_hidden_dim + step2_dim, head_hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(head_hidden_dim // 2, len(CLASSES)),
        )

        # Post-hoc calibration temperatures (fitted on select split, stored in state_dict).
        self.register_buffer("probs_temperature", torch.tensor(1.0, dtype=torch.float32))
        self.register_buffer("concrete_temperature", torch.tensor(1.0, dtype=torch.float32))

    def pool(
        self,
        hidden_states: torch.Tensor,
        target_mask: torch.Tensor,
        cls_index: torch.Tensor,
    ) -> torch.Tensor:
        # Compute pooling in fp32 for numerical stability under bf16 autocast.
        h = hidden_states.float()
        mask = target_mask.float().unsqueeze(-1)
        denom = mask.sum(dim=1).clamp(min=1.0)
        target_pool = (h * mask).sum(dim=1) / denom

        batch_indices = torch.arange(h.size(0), device=h.device)
        cls_pool = h[batch_indices, cls_index.long()]
        return torch.cat([target_pool, cls_pool], dim=-1)

    def forward(
        self,
        hidden_states: torch.Tensor,
        target_mask: torch.Tensor,
        cls_index: torch.Tensor,
    ) -> HeadOutputs:
        pooled = self.pool(hidden_states, target_mask, cls_index)
        z = self.trunk(pooled)

        owner_logits = self.owner_head(z)
        timing_logits = self.timing_head(z)
        kind_logits = self.kind_head(z)
        concrete_logit = self.concrete_head(z).squeeze(-1)

        step2_features = torch.cat([z, owner_logits, timing_logits, kind_logits], dim=-1)
        probs_logits = self.probs_head(step2_features)

        return HeadOutputs(
            probs_logits=probs_logits,
            owner_logits=owner_logits,
            timing_logits=timing_logits,
            kind_logits=kind_logits,
            concrete_logit=concrete_logit,
        )

    def calibrated_probs(self, probs_logits: torch.Tensor) -> torch.Tensor:
        temp = self.probs_temperature.to(device=probs_logits.device, dtype=torch.float32).clamp(min=0.05)
        return torch.softmax(probs_logits.float() / temp, dim=-1)

    def calibrated_concrete_prob(self, concrete_logit: torch.Tensor) -> torch.Tensor:
        temp = self.concrete_temperature.to(device=concrete_logit.device, dtype=torch.float32).clamp(min=0.05)
        return torch.sigmoid(concrete_logit.float() / temp)

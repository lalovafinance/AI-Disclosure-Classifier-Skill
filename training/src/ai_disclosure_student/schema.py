"""Canonical label enums and Step-3 consistency rules matching SKILL.md v0.6."""

from __future__ import annotations

from typing import Dict, Tuple

CLASSES: Tuple[str, ...] = ("Current", "Plan", "Demand", "Risk", "Generic", "NotAI")
OWNERS: Tuple[str, ...] = ("firm", "customers", "others", "none")
TIMINGS: Tuple[str, ...] = ("now", "planned", "hypothetical", "none")
KINDS: Tuple[str, ...] = (
    "use",
    "sell",
    "build",
    "invest",
    "demand",
    "threat",
    "regulation",
    "general",
    "not_ai",
)

CLASS_TO_IDX: Dict[str, int] = {name: i for i, name in enumerate(CLASSES)}
OWNER_TO_IDX: Dict[str, int] = {name: i for i, name in enumerate(OWNERS)}
TIMING_TO_IDX: Dict[str, int] = {name: i for i, name in enumerate(TIMINGS)}
KIND_TO_IDX: Dict[str, int] = {name: i for i, name in enumerate(KINDS)}

ACTIVITY_KINDS = frozenset({"use", "sell", "build", "invest"})
RISK_KINDS = frozenset({"threat", "regulation"})


def implied_class(owner: str, timing: str, kind: str) -> str:
    """Return the class implied by (owner, timing, kind) per Step 3 of SKILL.md.

    Table in SKILL.md Step 3:
      - NotAI:   kind == 'not_ai'
      - Current: owner == 'firm', timing == 'now', kind in {use, sell, build, invest}
      - Plan:    owner == 'firm', timing == 'planned', kind in {use, sell, build, invest}
      - Demand:  kind == 'demand' (owner usually customers/firm supplier; C2-C4 map here)
      - Risk:    kind in {threat, regulation}
      - Generic: everything else about AI
    """
    if kind == "not_ai":
        return "NotAI"
    if owner == "firm" and timing == "now" and kind in ACTIVITY_KINDS:
        return "Current"
    if owner == "firm" and timing == "planned" and kind in ACTIVITY_KINDS:
        return "Plan"
    if kind == "demand":
        return "Demand"
    if kind in RISK_KINDS:
        return "Risk"
    return "Generic"


def is_rule_consistent(owner: str, timing: str, kind: str, label: str) -> bool:
    """Check whether `label` matches the class implied by Step 2 answers."""
    return implied_class(owner, timing, kind) == label


def build_rule_mapping_tensor():
    """Return a [len(OWNERS), len(TIMINGS), len(KINDS), len(CLASSES)] one-hot lookup tensor.

    Used by the differentiable Step-3 consistency loss to map predicted soft distributions
    over (owner, timing, kind) into their implied distribution over the 6 classes.
    """
    import torch

    table = torch.zeros(
        (len(OWNERS), len(TIMINGS), len(KINDS), len(CLASSES)),
        dtype=torch.float32,
    )
    for o_idx, owner in enumerate(OWNERS):
        for t_idx, timing in enumerate(TIMINGS):
            for k_idx, kind in enumerate(KINDS):
                c_idx = CLASS_TO_IDX[implied_class(owner, timing, kind)]
                table[o_idx, t_idx, k_idx, c_idx] = 1.0
    return table

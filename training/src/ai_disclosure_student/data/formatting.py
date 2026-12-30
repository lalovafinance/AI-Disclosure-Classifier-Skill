"""Prompt formatting and exact [TARGET]-span tokenization for 10-K sentence records.

Design invariant (causal LM safety):
  During training, the teacher's short `why` rationale is appended *after* `cls_index`.
  Because causal attention / Gated DeltaNet only attends left-to-right, the hidden states
  at `[TARGET]` and `cls_index` cannot see `why` tokens and are identical at train and
  inference time.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class EncodedRecord:
    record_id: str
    input_ids: List[int]
    attention_mask: List[int]
    target_mask: List[int]        # 1 on [TARGET] tokens, 0 elsewhere
    cls_index: int                # Index of final prompt token (before any appended `why` tokens)
    why_labels: Optional[List[int]] = None  # -100 on prompt tokens, token IDs on `why` tokens


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())


def format_record_segments(record: Dict[str, Any]) -> Tuple[str, str, str]:
    """Split a record into (prefix, target, suffix) so target token positions are exact."""
    sub = _clean(record.get("subheading")) or "(none)"
    prev = _clean(record.get("prev")) or "(none)"
    target = _clean(record.get("target"))
    nxt = _clean(record.get("next")) or "(none)"

    prefix = f"[SUBHEADING] {sub}\n[PREV] {prev}\n[TARGET] "
    suffix = f"\n[NEXT] {nxt}\n[CLASSIFY]"
    return prefix, target, suffix


def _truncate_segments(
    prefix_ids: List[int],
    target_ids: List[int],
    suffix_ids: List[int],
    max_input_length: int,
) -> Tuple[List[int], List[int], List[int]]:
    """Preserve the full target sentence first, trimming suffix/prefix only when needed."""
    total = len(prefix_ids) + len(target_ids) + len(suffix_ids)
    if total <= max_input_length:
        return prefix_ids, target_ids, suffix_ids

    # Reserve at least 8 tokens for framing if target alone is huge.
    max_target = max(16, max_input_length - 16)
    if len(target_ids) > max_target:
        target_ids = target_ids[:max_target]

    remaining = max_input_length - len(target_ids)
    # Allocate ~60% of remaining context to prefix (subheading + prev), ~40% to suffix (next + [CLASSIFY]).
    prefix_budget = min(len(prefix_ids), max(4, int(remaining * 0.6)))
    suffix_budget = min(len(suffix_ids), remaining - prefix_budget)
    # Give any leftover budget back to prefix.
    leftover = remaining - (prefix_budget + suffix_budget)
    if leftover > 0 and len(prefix_ids) > prefix_budget:
        prefix_budget = min(len(prefix_ids), prefix_budget + leftover)

    # Keep the *end* of prefix (closest to target) and *start* of suffix (closest to target),
    # always preserving the final framing token of suffix.
    kept_prefix = prefix_ids[-prefix_budget:] if prefix_budget > 0 else []
    if suffix_budget <= 1:
        kept_suffix = suffix_ids[-1:] if suffix_ids else []
    else:
        kept_suffix = suffix_ids[: suffix_budget - 1] + suffix_ids[-1:]
    return kept_prefix, target_ids, kept_suffix


def encode_record(
    record: Dict[str, Any],
    tokenizer: Any,
    max_input_length: int = 448,
    include_why: bool = False,
    max_why_length: int = 48,
) -> EncodedRecord:
    """Tokenize a single 10-K sentence record with exact [TARGET] span tracking."""
    prefix, target, suffix = format_record_segments(record)

    prefix_ids: List[int] = tokenizer.encode(prefix, add_special_tokens=True)
    target_ids: List[int] = tokenizer.encode(target, add_special_tokens=False)
    suffix_ids: List[int] = tokenizer.encode(suffix, add_special_tokens=False)

    if not target_ids:
        # Degenerate empty target fallback: mark the last prefix token as target span.
        target_ids = [tokenizer.eos_token_id or 0]

    prefix_ids, target_ids, suffix_ids = _truncate_segments(
        prefix_ids, target_ids, suffix_ids, max_input_length=max_input_length
    )

    prompt_ids = prefix_ids + target_ids + suffix_ids
    target_mask = [0] * len(prefix_ids) + [1] * len(target_ids) + [0] * len(suffix_ids)
    cls_index = len(prompt_ids) - 1

    why_text = _clean(record.get("why")) if include_why else ""
    if include_why and why_text and max_why_length > 0:
        why_ids = tokenizer.encode(" " + why_text, add_special_tokens=False)[: max_why_length - 1]
        eos_id = tokenizer.eos_token_id
        if eos_id is not None:
            why_ids = why_ids + [eos_id]
        input_ids = prompt_ids + why_ids
        target_mask = target_mask + [0] * len(why_ids)
        why_labels = [-100] * len(prompt_ids) + why_ids
    else:
        input_ids = prompt_ids
        why_labels = [-100] * len(prompt_ids) if include_why else None

    return EncodedRecord(
        record_id=str(record.get("id", "")),
        input_ids=input_ids,
        attention_mask=[1] * len(input_ids),
        target_mask=target_mask,
        cls_index=cls_index,
        why_labels=why_labels,
    )

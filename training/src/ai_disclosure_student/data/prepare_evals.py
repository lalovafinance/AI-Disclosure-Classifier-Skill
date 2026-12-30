"""Build company-grouped train/select/test JSONL splits from evals/ or teacher outputs."""

from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from ..schema import CLASSES
from .dataset import read_jsonl, write_jsonl


def _company_group_from_filing_dir(dir_name: str) -> str:
    """Strip trailing 4-digit year so multi-year filings of the same firm stay in one split."""
    return re.sub(r"-\d{4}$", "", dir_name.strip().lower())


def load_evals_judge_records(evals_dir: str | Path) -> List[Dict[str, Any]]:
    """Join `evals/<filing>/input.jsonl` with `evals/<filing>/judge.json` into labeled records."""
    root = Path(evals_dir)
    merged: List[Dict[str, Any]] = []

    for filing_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        input_path = filing_dir / "input.jsonl"
        judge_path = filing_dir / "judge.json"
        if not input_path.exists() or not judge_path.exists():
            continue

        inputs = {r["id"]: r for r in read_jsonl(input_path)}
        judge_blob = json.loads(judge_path.read_text(encoding="utf-8-sig"))
        outputs = judge_blob.get("outputs", [])
        group_id = _company_group_from_filing_dir(filing_dir.name)

        for out in outputs:
            rec_id = out.get("id")
            if rec_id not in inputs:
                continue
            inp = inputs[rec_id]
            merged.append(
                {
                    "id": rec_id,
                    "group_id": group_id,
                    "filing": filing_dir.name,
                    "target": inp.get("target", ""),
                    "prev": inp.get("prev", ""),
                    "next": inp.get("next", ""),
                    "subheading": inp.get("subheading", ""),
                    "owner": out.get("owner"),
                    "timing": out.get("timing"),
                    "kind": out.get("kind"),
                    "label": out.get("label"),
                    "concrete": bool(out.get("concrete", False)),
                    "probs": out.get("probs"),
                    "why": out.get("why", ""),
                }
            )
    return merged


def merge_records_with_labels(
    inputs_jsonl: str | Path,
    labels_jsonl: str | Path,
    default_group_key: str = "group_id",
) -> List[Dict[str, Any]]:
    """Join raw `build_records.py` inputs with teacher `labels.jsonl` outputs."""
    inputs = {r["id"]: r for r in read_jsonl(inputs_jsonl)}
    labels = read_jsonl(labels_jsonl)
    merged: List[Dict[str, Any]] = []
    for lbl in labels:
        rec_id = lbl.get("id")
        if rec_id not in inputs:
            continue
        inp = inputs[rec_id]
        # Infer company/filing prefix from id (e.g., "vrsk26-1-001" -> "vrsk26") if group_id absent.
        inferred_group = str(rec_id).split("-")[0] if "-" in str(rec_id) else str(rec_id)
        group_id = inp.get(default_group_key) or lbl.get(default_group_key) or inferred_group
        merged.append({**inp, **lbl, "group_id": group_id})
    return merged


def group_stratified_split(
    records: Iterable[Dict[str, Any]],
    train_ratio: float = 0.70,
    select_ratio: float = 0.15,
    seed: int = 42,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Split records into train/select/test with ZERO company/group leakage across splits.

    Greedily assigns company groups (ordered rarest-class first) to balance rare classes
    such as Plan, Demand, and NotAI across splits.
    """
    if not (0.0 < train_ratio < 1.0) or not (0.0 < select_ratio < 1.0) or (train_ratio + select_ratio >= 1.0):
        raise ValueError("train_ratio and select_ratio must be positive and sum to < 1.0")

    by_group: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    total_class_counts: Counter[str] = Counter()
    for rec in records:
        gid = str(rec.get("group_id") or rec.get("filing") or str(rec["id"]).split("-")[0])
        by_group[gid].append(rec)
        total_class_counts[rec["label"]] += 1

    rng = random.Random(seed)
    groups = list(by_group.items())
    rng.shuffle(groups)

    # Sort groups that contain rare classes first so rare labels don't all land in one split.
    def group_priority(item: Tuple[str, List[Dict[str, Any]]]) -> Tuple[int, int]:
        _, rows = item
        min_freq = min(total_class_counts[r["label"]] for r in rows)
        return (min_freq, -len(rows))

    groups.sort(key=group_priority)

    ratios = {"train": train_ratio, "select": select_ratio, "test": 1.0 - train_ratio - select_ratio}
    total_n = sum(len(rows) for _, rows in groups)
    target_n = {k: ratios[k] * total_n for k in ratios}
    target_cls = {k: {c: ratios[k] * total_class_counts[c] for c in CLASSES} for k in ratios}

    split_rows: Dict[str, List[Dict[str, Any]]] = {"train": [], "select": [], "test": []}
    split_cls: Dict[str, Counter[str]] = {k: Counter() for k in ratios}

    for _, rows in groups:
        g_counts = Counter(r["label"] for r in rows)

        def deficit_score(split_name: str) -> float:
            # Prefer the split with the highest relative need for this group's rare classes + total size.
            size_need = (target_n[split_name] - len(split_rows[split_name])) / max(target_n[split_name], 1.0)
            cls_need = 0.0
            for cls, cnt in g_counts.items():
                denom = max(target_cls[split_name][cls], 0.5)
                cls_need += (cnt / max(total_class_counts[cls], 1)) * (
                    (target_cls[split_name][cls] - split_cls[split_name][cls]) / denom
                )
            return cls_need * 2.0 + size_need

        chosen = max(ratios.keys(), key=deficit_score)
        split_rows[chosen].extend(rows)
        split_cls[chosen].update(g_counts)

    for rows in split_rows.values():
        rng.shuffle(rows)
    return split_rows["train"], split_rows["select"], split_rows["test"]


def save_splits(
    out_dir: str | Path,
    train_rows: List[Dict[str, Any]],
    select_rows: List[Dict[str, Any]],
    test_rows: List[Dict[str, Any]],
) -> Dict[str, Dict[str, int]]:
    out = Path(out_dir)
    write_jsonl(out / "train.jsonl", train_rows)
    write_jsonl(out / "select.jsonl", select_rows)
    write_jsonl(out / "test.jsonl", test_rows)
    return {
        "train": dict(Counter(r["label"] for r in train_rows)),
        "select": dict(Counter(r["label"] for r in select_rows)),
        "test": dict(Counter(r["label"] for r in test_rows)),
    }

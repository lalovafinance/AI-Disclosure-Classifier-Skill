"""PyTorch Dataset and dynamic-padding DataCollator for 10-K disclosure records."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import torch
from torch.utils.data import Dataset

from ..schema import CLASSES, CLASS_TO_IDX, KIND_TO_IDX, OWNER_TO_IDX, TIMING_TO_IDX
from .formatting import encode_record


def read_jsonl(path: str | Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            text = line.strip()
            if text:
                records.append(json.loads(text))
    return records


def write_jsonl(path: str | Path, records: List[Dict[str, Any]]) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _extract_probs_vector(record: Dict[str, Any]) -> List[float]:
    probs = record.get("probs")
    if isinstance(probs, dict):
        vec = [float(probs.get(cls, 0.0)) for cls in CLASSES]
        total = sum(vec)
        if total > 0:
            return [v / total for v in vec]
    # Fallback to one-hot if only hard `label` is present.
    label = record["label"]
    vec = [0.0] * len(CLASSES)
    vec[CLASS_TO_IDX[label]] = 1.0
    return vec


class DisclosureRecordDataset(Dataset):
    """Dataset of masked 10-K sentence records (labeled for train/eval or unlabeled for inference)."""

    def __init__(
        self,
        records: List[Dict[str, Any]],
        tokenizer: Any,
        max_input_length: int = 448,
        include_why: bool = False,
        max_why_length: int = 48,
        labeled: bool = True,
    ) -> None:
        self.records = records
        self.tokenizer = tokenizer
        self.max_input_length = max_input_length
        self.include_why = include_why and labeled
        self.max_why_length = max_why_length
        self.labeled = labeled

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, idx: int) -> Dict[str, Any]:
        rec = self.records[idx]
        enc = encode_record(
            rec,
            tokenizer=self.tokenizer,
            max_input_length=self.max_input_length,
            include_why=self.include_why,
            max_why_length=self.max_why_length,
        )
        item: Dict[str, Any] = {
            "id": enc.record_id,
            "input_ids": enc.input_ids,
            "attention_mask": enc.attention_mask,
            "target_mask": enc.target_mask,
            "cls_index": enc.cls_index,
        }
        if enc.why_labels is not None:
            item["why_labels"] = enc.why_labels

        if self.labeled:
            probs = _extract_probs_vector(rec)
            label_idx = CLASS_TO_IDX[rec["label"]] if "label" in rec else int(max(range(len(probs)), key=probs.__getitem__))
            item["target_probs"] = probs
            item["label_idx"] = label_idx
            item["owner_idx"] = OWNER_TO_IDX.get(str(rec.get("owner", "")), -100)
            item["timing_idx"] = TIMING_TO_IDX.get(str(rec.get("timing", "")), -100)
            item["kind_idx"] = KIND_TO_IDX.get(str(rec.get("kind", "")), -100)
            concrete = rec.get("concrete")
            item["concrete"] = float(bool(concrete)) if concrete is not None else -1.0
        return item


class ClassificationBatchCollator:
    """Right-pads sequences dynamically to the batch max length (multiple of 8 for Tensor Cores)."""

    def __init__(self, pad_token_id: int, pad_to_multiple_of: int = 8) -> None:
        self.pad_token_id = pad_token_id
        self.pad_to_multiple_of = pad_to_multiple_of

    def __call__(self, features: List[Dict[str, Any]]) -> Dict[str, Any]:
        max_len = max(len(f["input_ids"]) for f in features)
        if self.pad_to_multiple_of > 1 and max_len % self.pad_to_multiple_of != 0:
            max_len = ((max_len // self.pad_to_multiple_of) + 1) * self.pad_to_multiple_of

        batch_size = len(features)
        input_ids = torch.full((batch_size, max_len), self.pad_token_id, dtype=torch.long)
        attention_mask = torch.zeros((batch_size, max_len), dtype=torch.long)
        target_mask = torch.zeros((batch_size, max_len), dtype=torch.float32)
        cls_index = torch.zeros((batch_size,), dtype=torch.long)

        has_why = "why_labels" in features[0]
        why_labels: Optional[torch.Tensor] = (
            torch.full((batch_size, max_len), -100, dtype=torch.long) if has_why else None
        )

        ids: List[str] = []
        for row, feat in enumerate(features):
            seq_len = len(feat["input_ids"])
            ids.append(feat["id"])
            input_ids[row, :seq_len] = torch.tensor(feat["input_ids"], dtype=torch.long)
            attention_mask[row, :seq_len] = torch.tensor(feat["attention_mask"], dtype=torch.long)
            target_mask[row, :seq_len] = torch.tensor(feat["target_mask"], dtype=torch.float32)
            cls_index[row] = feat["cls_index"]
            if why_labels is not None and "why_labels" in feat:
                why_labels[row, :seq_len] = torch.tensor(feat["why_labels"], dtype=torch.long)

        batch: Dict[str, Any] = {
            "ids": ids,
            "input_ids": input_ids,
            "attention_mask": attention_mask,
            "target_mask": target_mask,
            "cls_index": cls_index,
        }
        if why_labels is not None:
            batch["why_labels"] = why_labels

        if "target_probs" in features[0]:
            batch["target_probs"] = torch.tensor([f["target_probs"] for f in features], dtype=torch.float32)
            batch["label_idx"] = torch.tensor([f["label_idx"] for f in features], dtype=torch.long)
            batch["owner_idx"] = torch.tensor([f["owner_idx"] for f in features], dtype=torch.long)
            batch["timing_idx"] = torch.tensor([f["timing_idx"] for f in features], dtype=torch.long)
            batch["kind_idx"] = torch.tensor([f["kind_idx"] for f in features], dtype=torch.long)
            batch["concrete"] = torch.tensor([f["concrete"] for f in features], dtype=torch.float32)
        return batch

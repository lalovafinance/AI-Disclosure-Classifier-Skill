"""Batched single-forward-pass inference and uncertainty routing for active learning / escalation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import torch
from torch.utils.data import DataLoader
from tqdm import tqdm

from ..data.dataset import ClassificationBatchCollator, DisclosureRecordDataset, read_jsonl, write_jsonl
from ..model.backbone import resolve_dtype
from ..model.classifier import AIDisclosureStudent
from ..schema import CLASSES, KINDS, OWNERS, TIMINGS, is_rule_consistent


@dataclass
class PredictionResult:
    labels: List[Dict[str, Any]]
    uncertain: List[Dict[str, Any]]


class StudentPredictor:
    """Runs fast head-only inference (zero token generation) and formats outputs for company_measures.py."""

    def __init__(
        self,
        checkpoint_dir: str | Path,
        device: Optional[str] = None,
        batch_size: int = 32,
    ) -> None:
        if device is None:
            if not torch.cuda.is_available():
                raise RuntimeError(
                    f"CUDA is not available (torch={torch.__version__}, torch.version.cuda={torch.version.cuda}). "
                    "Refusing to silently fall back to CPU for inference. Pass --device cpu explicitly if intended."
                )
            self.device = torch.device("cuda")
        else:
            self.device = torch.device(device)
        self.batch_size = batch_size
        self.model, self.tokenizer, self.meta = AIDisclosureStudent.from_checkpoint(
            checkpoint_dir, device=self.device
        )
        self.model.drop_lm_head()
        self.max_input_length = int(self.meta.get("model", {}).get("max_input_length", 448))
        self.amp_dtype = resolve_dtype(self.meta.get("model", {}).get("dtype", "bfloat16"))
        self.use_amp = self.device.type == "cuda" and self.amp_dtype in (torch.bfloat16, torch.float16)

    @torch.no_grad()
    def predict_records(
        self,
        records: List[Dict[str, Any]],
        confidence_threshold: float = 0.75,
        show_progress: bool = True,
    ) -> PredictionResult:
        dataset = DisclosureRecordDataset(
            records=records,
            tokenizer=self.tokenizer,
            max_input_length=self.max_input_length,
            include_why=False,
            labeled=False,
        )
        collator = ClassificationBatchCollator(pad_token_id=self.tokenizer.pad_token_id)
        loader = DataLoader(dataset, batch_size=self.batch_size, shuffle=False, collate_fn=collator)

        by_id = {str(r["id"]): r for r in records}
        labels_out: List[Dict[str, Any]] = []
        uncertain_out: List[Dict[str, Any]] = []

        iterator = tqdm(loader, desc="Scoring sentences", disable=not show_progress)
        for batch in iterator:
            input_ids = batch["input_ids"].to(self.device, non_blocking=True)
            attention_mask = batch["attention_mask"].to(self.device, non_blocking=True)
            target_mask = batch["target_mask"].to(self.device, non_blocking=True)
            cls_index = batch["cls_index"].to(self.device, non_blocking=True)

            with torch.amp.autocast(device_type=self.device.type, dtype=self.amp_dtype, enabled=self.use_amp):
                out = self.model(
                    input_ids=input_ids,
                    attention_mask=attention_mask,
                    target_mask=target_mask,
                    cls_index=cls_index,
                    why_labels=None,
                )

            heads = out.heads
            probs_batch = self.model.heads.calibrated_probs(heads.probs_logits).cpu().tolist()
            conc_batch = self.model.heads.calibrated_concrete_prob(heads.concrete_logit).cpu().tolist()
            owner_idx = heads.owner_logits.argmax(dim=-1).cpu().tolist()
            timing_idx = heads.timing_logits.argmax(dim=-1).cpu().tolist()
            kind_idx = heads.kind_logits.argmax(dim=-1).cpu().tolist()

            for i, rec_id in enumerate(batch["ids"]):
                raw_probs = probs_batch[i]
                # Round cleanly while keeping exact sum == 1.0 within company_measures.py tolerance.
                rounded = [round(p, 4) for p in raw_probs]
                top_i = max(range(len(CLASSES)), key=lambda idx: raw_probs[idx])
                drift = round(1.0 - sum(rounded), 4)
                rounded[top_i] = round(max(0.0, rounded[top_i] + drift), 4)

                owner = OWNERS[owner_idx[i]]
                timing = TIMINGS[timing_idx[i]]
                kind = KINDS[kind_idx[i]]
                label = CLASSES[top_i]
                concrete = bool(conc_batch[i] >= 0.5) if label != "NotAI" else False
                max_prob = float(raw_probs[top_i])
                consistent = is_rule_consistent(owner, timing, kind, label)

                row = {
                    "id": rec_id,
                    "owner": owner,
                    "timing": timing,
                    "kind": kind,
                    "label": label,
                    "concrete": concrete,
                    "probs": {cls: rounded[j] for j, cls in enumerate(CLASSES)},
                    "why": "",
                }
                labels_out.append(row)

                if (max_prob < confidence_threshold) or (not consistent):
                    src = by_id.get(rec_id, {})
                    uncertain_out.append(
                        {
                            "id": rec_id,
                            "target": src.get("target", ""),
                            "prev": src.get("prev", ""),
                            "next": src.get("next", ""),
                            "subheading": src.get("subheading", ""),
                            "student_label": label,
                            "student_max_prob": round(max_prob, 4),
                            "student_consistent": consistent,
                            "student_step2": {"owner": owner, "timing": timing, "kind": kind},
                        }
                    )

        return PredictionResult(labels=labels_out, uncertain=uncertain_out)

    def predict_file(
        self,
        records_jsonl: str | Path,
        out_labels_jsonl: str | Path,
        out_uncertain_jsonl: Optional[str | Path] = None,
        confidence_threshold: float = 0.75,
    ) -> Dict[str, Any]:
        records = read_jsonl(records_jsonl)
        result = self.predict_records(records, confidence_threshold=confidence_threshold)
        write_jsonl(out_labels_jsonl, result.labels)
        if out_uncertain_jsonl is not None:
            write_jsonl(out_uncertain_jsonl, result.uncertain)
        return {
            "scored": len(result.labels),
            "uncertain": len(result.uncertain),
            "uncertain_rate": round(len(result.uncertain) / max(1, len(result.labels)), 4),
            "out_labels": str(out_labels_jsonl),
        }

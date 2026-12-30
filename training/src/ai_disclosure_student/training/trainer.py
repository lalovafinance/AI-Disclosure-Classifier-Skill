"""Unquantized bf16 training loop with gradient accumulation, checkpointing, and calibration."""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
from torch.utils.data import DataLoader
from tqdm import tqdm

from ..config import ExperimentConfig
from ..model.backbone import resolve_dtype
from ..model.classifier import AIDisclosureStudent
from .calibration import CalibrationResult, fit_temperature_calibration
from .losses import DisclosureDistillationLoss
from .metrics import EvalSummary, compute_eval_metrics


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _move_batch_to_device(batch: Dict[str, Any], device: torch.device) -> Dict[str, Any]:
    return {
        k: (v.to(device, non_blocking=True) if isinstance(v, torch.Tensor) else v)
        for k, v in batch.items()
    }


def _build_cosine_schedule(
    optimizer: torch.optim.Optimizer,
    total_steps: int,
    warmup_ratio: float,
) -> torch.optim.lr_scheduler.LambdaLR:
    warmup_steps = max(1, int(total_steps * warmup_ratio))

    def lr_lambda(step: int) -> float:
        if step < warmup_steps:
            return float(step + 1) / float(warmup_steps)
        progress = float(step - warmup_steps) / float(max(1, total_steps - warmup_steps))
        return max(0.05, 0.5 * (1.0 + math.cos(math.pi * progress)))

    return torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)


class StudentTrainer:
    """Orchestrates bf16 LoRA distillation, validation selection, and post-hoc calibration."""

    def __init__(
        self,
        model: AIDisclosureStudent,
        tokenizer: Any,
        cfg: ExperimentConfig,
        train_loader: DataLoader,
        select_loader: DataLoader,
        test_loader: Optional[DataLoader] = None,
        device: Optional[torch.device] = None,
        allow_cpu: bool = False,
    ) -> None:
        self.model = model
        self.tokenizer = tokenizer
        self.cfg = cfg
        self.train_loader = train_loader
        self.select_loader = select_loader
        self.test_loader = test_loader

        if device is None:
            if not torch.cuda.is_available():
                if not allow_cpu:
                    raise RuntimeError(
                        f"CUDA is not available (torch={torch.__version__}, torch.version.cuda={torch.version.cuda}). "
                        "Refusing to silently fall back to CPU for LLM training. "
                        "Install a CUDA build of PyTorch (e.g. `pip install --force-reinstall torch==2.16.0+cu132 "
                        "--index-url https://download.pytorch.org/whl/cu132`) or pass --allow-cpu explicitly."
                    )
                self.device = torch.device("cpu")
            else:
                self.device = torch.device("cuda")
        else:
            self.device = device

        self.amp_dtype = resolve_dtype(cfg.model.dtype)
        self.use_amp = self.device.type == "cuda" and self.amp_dtype in (torch.bfloat16, torch.float16)

        if self.device.type == "cuda":
            props = torch.cuda.get_device_properties(self.device)
            vram_gb = props.total_memory / (1024**3)
            print(f"Training device: {props.name} ({vram_gb:.1f} GB VRAM) | amp={cfg.model.dtype}")
        else:
            print("Training device: CPU (--allow-cpu enabled)")

        self.model.to(self.device)
        self.criterion = DisclosureDistillationLoss(cfg.loss).to(self.device)

        self.output_dir = Path(cfg.training.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        cfg.save_yaml(self.output_dir / "resolved_config.yaml")

    @torch.no_grad()
    def _collect_logits(self, loader: DataLoader) -> Dict[str, torch.Tensor]:
        self.model.eval()
        buckets: Dict[str, List[torch.Tensor]] = {
            "probs_logits": [],
            "owner_logits": [],
            "timing_logits": [],
            "kind_logits": [],
            "concrete_logit": [],
            "target_probs": [],
            "label_idx": [],
            "owner_idx": [],
            "timing_idx": [],
            "kind_idx": [],
            "concrete": [],
        }

        for raw_batch in loader:
            batch = _move_batch_to_device(raw_batch, self.device)
            with torch.amp.autocast(device_type=self.device.type, dtype=self.amp_dtype, enabled=self.use_amp):
                out = self.model(
                    input_ids=batch["input_ids"],
                    attention_mask=batch["attention_mask"],
                    target_mask=batch["target_mask"],
                    cls_index=batch["cls_index"],
                    why_labels=None,
                )
            heads = out.heads
            buckets["probs_logits"].append(heads.probs_logits.float().cpu())
            buckets["owner_logits"].append(heads.owner_logits.float().cpu())
            buckets["timing_logits"].append(heads.timing_logits.float().cpu())
            buckets["kind_logits"].append(heads.kind_logits.float().cpu())
            buckets["concrete_logit"].append(heads.concrete_logit.float().cpu())
            buckets["target_probs"].append(batch["target_probs"].float().cpu())
            buckets["label_idx"].append(batch["label_idx"].long().cpu())
            buckets["owner_idx"].append(batch["owner_idx"].long().cpu())
            buckets["timing_idx"].append(batch["timing_idx"].long().cpu())
            buckets["kind_idx"].append(batch["kind_idx"].long().cpu())
            buckets["concrete"].append(batch["concrete"].float().cpu())

        return {k: torch.cat(v, dim=0) for k, v in buckets.items()}

    def evaluate(self, loader: DataLoader) -> Tuple[EvalSummary, Dict[str, torch.Tensor]]:
        collected = self._collect_logits(loader)
        probs = self.model.heads.calibrated_probs(collected["probs_logits"]).numpy()
        concrete_prob = self.model.heads.calibrated_concrete_prob(collected["concrete_logit"]).numpy()

        summary = compute_eval_metrics(
            pred_probs=probs,
            target_probs=collected["target_probs"].numpy(),
            true_label_idx=collected["label_idx"].numpy(),
            pred_owner_idx=collected["owner_logits"].argmax(dim=-1).numpy(),
            true_owner_idx=collected["owner_idx"].numpy(),
            pred_timing_idx=collected["timing_logits"].argmax(dim=-1).numpy(),
            true_timing_idx=collected["timing_idx"].numpy(),
            pred_kind_idx=collected["kind_logits"].argmax(dim=-1).numpy(),
            true_kind_idx=collected["kind_idx"].numpy(),
            pred_concrete_prob=concrete_prob,
            true_concrete=collected["concrete"].numpy(),
        )
        return summary, collected

    def fit(self) -> Dict[str, Any]:
        tcfg = self.cfg.training
        seed_everything(tcfg.seed)

        param_groups = self.model.parameter_groups(
            backbone_lr=tcfg.learning_rate,
            head_lr=tcfg.head_learning_rate,
            weight_decay=tcfg.weight_decay,
        )
        optimizer = torch.optim.AdamW(param_groups)
        steps_per_epoch = max(1, math.ceil(len(self.train_loader) / tcfg.grad_accum_steps))
        total_steps = steps_per_epoch * tcfg.epochs
        scheduler = _build_cosine_schedule(optimizer, total_steps=total_steps, warmup_ratio=tcfg.warmup_ratio)

        best_score = -1e9
        best_ckpt_dir = self.output_dir / "best_checkpoint"
        history: List[Dict[str, Any]] = []
        global_step = 0

        for epoch in range(1, tcfg.epochs + 1):
            self.model.train()
            optimizer.zero_grad(set_to_none=True)
            running: Dict[str, float] = {}
            n_batches = 0

            pbar = tqdm(self.train_loader, desc=f"Epoch {epoch}/{tcfg.epochs}", leave=False)
            for step_idx, raw_batch in enumerate(pbar, start=1):
                batch = _move_batch_to_device(raw_batch, self.device)
                with torch.amp.autocast(device_type=self.device.type, dtype=self.amp_dtype, enabled=self.use_amp):
                    outputs = self.model(
                        input_ids=batch["input_ids"],
                        attention_mask=batch["attention_mask"],
                        target_mask=batch["target_mask"],
                        cls_index=batch["cls_index"],
                        why_labels=batch.get("why_labels"),
                    )
                    loss_breakdown = self.criterion(outputs, batch)
                    scaled_loss = loss_breakdown.total / tcfg.grad_accum_steps

                scaled_loss.backward()
                n_batches += 1
                for k, v in loss_breakdown.scalars().items():
                    running[k] = running.get(k, 0.0) + v

                is_update = (step_idx % tcfg.grad_accum_steps == 0) or (step_idx == len(self.train_loader))
                if is_update:
                    torch.nn.utils.clip_grad_norm_(
                        [p for p in self.model.parameters() if p.requires_grad],
                        max_norm=tcfg.max_grad_norm,
                    )
                    optimizer.step()
                    scheduler.step()
                    optimizer.zero_grad(set_to_none=True)
                    global_step += 1

                    if global_step % tcfg.log_every_steps == 0:
                        pbar.set_postfix(
                            loss=f"{running['total'] / n_batches:.3f}",
                            kl=f"{running['probs_kl'] / n_batches:.3f}",
                            cons=f"{running['consistency'] / n_batches:.3f}",
                        )

            select_summary, _ = self.evaluate(self.select_loader)
            epoch_record = {
                "epoch": epoch,
                "train_loss": {k: v / max(1, n_batches) for k, v in running.items()},
                "select": select_summary.to_dict(),
            }
            history.append(epoch_record)

            print(
                f"Epoch {epoch}/{tcfg.epochs} | "
                f"train_loss={epoch_record['train_loss']['total']:.4f} | "
                f"select acc={select_summary.accuracy:.3f} macro_f1={select_summary.macro_f1:.3f} "
                f"cur_P/R={select_summary.current_precision:.3f}/{select_summary.current_recall:.3f} "
                f"cons={select_summary.rule_consistency_rate:.3f} brier={select_summary.probs_brier:.4f}"
            )

            if select_summary.selection_score > best_score:
                best_score = select_summary.selection_score
                self.model.save_checkpoint(
                    best_ckpt_dir,
                    cfg=self.cfg,
                    tokenizer=self.tokenizer,
                    extra_meta={"best_epoch": epoch, "select_metrics": select_summary.to_dict()},
                )

        # Reload best heads for calibration + final test evaluation.
        best_heads = torch.load(best_ckpt_dir / "heads.pt", map_location=self.device, weights_only=True)
        self.model.heads.load_state_dict(best_heads)
        if self.model.is_peft:
            from peft import set_peft_model_state_dict
            from safetensors.torch import load_file

            safetensors_path = best_ckpt_dir / "adapter" / "adapter_model.safetensors"
            bin_path = best_ckpt_dir / "adapter" / "adapter_model.bin"
            if safetensors_path.exists():
                set_peft_model_state_dict(
                    self.model.backbone,
                    load_file(str(safetensors_path), device=str(self.device)),
                )
            elif bin_path.exists():
                set_peft_model_state_dict(
                    self.model.backbone,
                    torch.load(bin_path, map_location=self.device, weights_only=True),
                )

        calibration_dict: Optional[Dict[str, Any]] = None
        if tcfg.calibrate_on_select:
            _, select_logits = self.evaluate(self.select_loader)
            cal: CalibrationResult = fit_temperature_calibration(
                probs_logits=select_logits["probs_logits"],
                target_probs=select_logits["target_probs"],
                concrete_logits=select_logits["concrete_logit"],
                concrete_targets=select_logits["concrete"],
            )
            self.model.heads.probs_temperature.fill_(cal.probs_temperature)
            self.model.heads.concrete_temperature.fill_(cal.concrete_temperature)
            calibration_dict = cal.__dict__
            print(
                f"Calibrated on select | T_probs={cal.probs_temperature:.3f} "
                f"Brier {cal.probs_brier_before:.4f} -> {cal.probs_brier_after:.4f} | "
                f"T_concrete={cal.concrete_temperature:.3f}"
            )
            select_after, _ = self.evaluate(self.select_loader)
            self.model.save_checkpoint(
                best_ckpt_dir,
                cfg=self.cfg,
                tokenizer=self.tokenizer,
                extra_meta={"calibration": calibration_dict, "select_metrics": select_after.to_dict()},
            )

        report: Dict[str, Any] = {
            "best_checkpoint": str(best_ckpt_dir),
            "history": history,
            "calibration": calibration_dict,
        }

        if self.test_loader is not None:
            test_summary, _ = self.evaluate(self.test_loader)
            report["test"] = test_summary.to_dict()
            print(
                f"TEST | acc={test_summary.accuracy:.3f} macro_f1={test_summary.macro_f1:.3f} "
                f"cur_P/R={test_summary.current_precision:.3f}/{test_summary.current_recall:.3f} "
                f"cons={test_summary.rule_consistency_rate:.3f} brier={test_summary.probs_brier:.4f}"
            )

        (self.output_dir / "training_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

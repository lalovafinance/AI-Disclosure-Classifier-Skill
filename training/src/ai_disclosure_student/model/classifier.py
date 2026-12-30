"""Full AIDisclosureStudent nn.Module with VRAM-efficient train-only `why` distillation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import torch
import torch.nn as nn
import torch.nn.functional as F

from ..config import ExperimentConfig, LoraConfigSettings, ModelConfig
from .backbone import load_backbone, load_tokenizer
from .heads import HeadOutputs, MultiTaskDisclosureHeads


@dataclass
class StudentForwardOutput:
    heads: HeadOutputs
    why_lm_loss: Optional[torch.Tensor] = None


class AIDisclosureStudent(nn.Module):
    """Single-forward-pass multi-head student backed by Qwen3.5-2B (or any HF transformer)."""

    def __init__(
        self,
        backbone: nn.Module,
        hidden_size: int,
        head_hidden_dim: int = 512,
        head_dropout: float = 0.1,
        lm_head: Optional[nn.Module] = None,
        is_peft: bool = False,
    ) -> None:
        super().__init__()
        self.backbone = backbone
        self.heads = MultiTaskDisclosureHeads(
            hidden_size=hidden_size,
            head_hidden_dim=head_hidden_dim,
            dropout=head_dropout,
        )
        self.lm_head = lm_head
        self.is_peft = is_peft

    def _compute_masked_why_loss(
        self,
        hidden_states: torch.Tensor,
        why_labels: torch.Tensor,
    ) -> Optional[torch.Tensor]:
        """Project ONLY the valid `why` token positions through lm_head to avoid huge vocab VRAM spikes."""
        if self.lm_head is None:
            return None
        # Standard next-token causal shift: token t predicts label t+1.
        shift_hidden = hidden_states[:, :-1, :]
        shift_labels = why_labels[:, 1:]
        valid_mask = shift_labels.ne(-100)
        if not bool(valid_mask.any()):
            return None

        valid_hidden = shift_hidden[valid_mask]          # [N_valid, H]
        valid_targets = shift_labels[valid_mask]         # [N_valid]
        logits = self.lm_head(valid_hidden).float()      # [N_valid, V]
        return F.cross_entropy(logits, valid_targets)

    def forward(
        self,
        input_ids: torch.Tensor,
        attention_mask: torch.Tensor,
        target_mask: torch.Tensor,
        cls_index: torch.Tensor,
        why_labels: Optional[torch.Tensor] = None,
    ) -> StudentForwardOutput:
        backbone_out = self.backbone(
            input_ids=input_ids,
            attention_mask=attention_mask,
            use_cache=False,
            return_dict=True,
        )
        hidden_states = backbone_out.last_hidden_state
        head_outputs = self.heads(
            hidden_states=hidden_states,
            target_mask=target_mask,
            cls_index=cls_index,
        )

        why_loss = None
        if why_labels is not None and self.training and self.lm_head is not None:
            why_loss = self._compute_masked_why_loss(hidden_states, why_labels)

        return StudentForwardOutput(heads=head_outputs, why_lm_loss=why_loss)

    def drop_lm_head(self) -> None:
        """Drop train-only lm_head before inference to save memory."""
        self.lm_head = None

    def parameter_groups(self, backbone_lr: float, head_lr: float, weight_decay: float):
        no_decay = ("bias", "norm", "layernorm", "rmsnorm")

        def split_decay(named_params):
            decay, nodecay = [], []
            for name, param in named_params:
                if not param.requires_grad:
                    continue
                if any(nd in name.lower() for nd in no_decay):
                    nodecay.append(param)
                else:
                    decay.append(param)
            return decay, nodecay

        bb_decay, bb_nodecay = split_decay(self.backbone.named_parameters())
        hd_decay, hd_nodecay = split_decay(self.heads.named_parameters())

        groups = []
        if bb_decay:
            groups.append({"params": bb_decay, "lr": backbone_lr, "weight_decay": weight_decay})
        if bb_nodecay:
            groups.append({"params": bb_nodecay, "lr": backbone_lr, "weight_decay": 0.0})
        if hd_decay:
            groups.append({"params": hd_decay, "lr": head_lr, "weight_decay": weight_decay})
        if hd_nodecay:
            groups.append({"params": hd_nodecay, "lr": head_lr, "weight_decay": 0.0})
        return groups

    def save_checkpoint(
        self,
        checkpoint_dir: str | Path,
        cfg: ExperimentConfig,
        tokenizer: Any,
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        out = Path(checkpoint_dir)
        out.mkdir(parents=True, exist_ok=True)

        if self.is_peft:
            self.backbone.save_pretrained(out / "adapter")
        else:
            self.backbone.save_pretrained(out / "backbone")

        torch.save(self.heads.state_dict(), out / "heads.pt")
        tokenizer.save_pretrained(out / "tokenizer")

        meta = {
            "model": cfg.model.__dict__,
            "lora": cfg.lora.__dict__,
            "is_peft": self.is_peft,
            "hidden_size": self.heads.hidden_size,
            "probs_temperature": float(self.heads.probs_temperature.item()),
            "concrete_temperature": float(self.heads.concrete_temperature.item()),
        }
        if extra_meta:
            meta.update(extra_meta)
        (out / "student_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    @classmethod
    def from_config(cls, cfg: ExperimentConfig, keep_lm_head: Optional[bool] = None) -> "AIDisclosureStudent":
        use_lm_head = (cfg.loss.why_lm_weight > 0.0) if keep_lm_head is None else keep_lm_head
        loaded = load_backbone(
            model_cfg=cfg.model,
            lora_cfg=cfg.lora,
            keep_lm_head=use_lm_head,
            trainable=True,
        )
        return cls(
            backbone=loaded.backbone,
            hidden_size=loaded.hidden_size,
            head_hidden_dim=cfg.model.head_hidden_dim,
            head_dropout=cfg.model.head_dropout,
            lm_head=loaded.lm_head,
            is_peft=loaded.is_peft,
        )

    @classmethod
    def from_checkpoint(
        cls,
        checkpoint_dir: str | Path,
        device: str | torch.device = "cuda",
    ) -> tuple["AIDisclosureStudent", Any, Dict[str, Any]]:
        ckpt = Path(checkpoint_dir)
        meta = json.loads((ckpt / "student_meta.json").read_text(encoding="utf-8"))
        model_cfg = ModelConfig(**meta["model"])
        lora_cfg = LoraConfigSettings(**meta["lora"])
        tokenizer = load_tokenizer(ckpt / "tokenizer")

        if meta.get("is_peft", False):
            loaded = load_backbone(
                model_cfg=model_cfg,
                lora_cfg=lora_cfg,
                keep_lm_head=False,
                adapter_path=ckpt / "adapter",
                trainable=False,
            )
        else:
            model_cfg.name_or_path = str(ckpt / "backbone")
            loaded = load_backbone(
                model_cfg=model_cfg,
                lora_cfg=LoraConfigSettings(enabled=False),
                keep_lm_head=False,
                trainable=False,
            )

        student = cls(
            backbone=loaded.backbone,
            hidden_size=loaded.hidden_size,
            head_hidden_dim=model_cfg.head_hidden_dim,
            head_dropout=model_cfg.head_dropout,
            lm_head=None,
            is_peft=loaded.is_peft,
        )
        heads_state = torch.load(ckpt / "heads.pt", map_location="cpu", weights_only=True)
        student.heads.load_state_dict(heads_state)
        student.to(device)
        student.eval()
        return student, tokenizer, meta

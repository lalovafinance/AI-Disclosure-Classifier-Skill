"""Typed configuration dataclasses with YAML loading and serialization."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List

import yaml


@dataclass
class ModelConfig:
    name_or_path: str = "Qwen/Qwen3.5-2B"
    dtype: str = "bfloat16"
    attn_implementation: str = "sdpa"
    drop_vision_tower: bool = True
    gradient_checkpointing: bool = True
    max_input_length: int = 448
    max_why_length: int = 48
    head_hidden_dim: int = 512
    head_dropout: float = 0.1


@dataclass
class LoraConfigSettings:
    enabled: bool = True
    r: int = 16
    alpha: int = 32
    dropout: float = 0.05
    target_modules: List[str] = field(
        default_factory=lambda: [
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "in_proj_qkv",
            "in_proj_z",
            "in_proj_b",
            "in_proj_a",
            "out_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ]
    )


@dataclass
class LossConfig:
    probs_kl_weight: float = 2.0
    owner_weight: float = 0.5
    timing_weight: float = 0.5
    kind_weight: float = 1.0
    concrete_weight: float = 0.75
    consistency_weight: float = 0.5
    why_lm_weight: float = 0.25
    use_class_balanced_ce: bool = False


@dataclass
class TrainingConfig:
    seed: int = 42
    output_dir: str = "runs/qwen3_5_2b_bf16"
    epochs: int = 5
    batch_size: int = 4
    eval_batch_size: int = 16
    grad_accum_steps: int = 8
    learning_rate: float = 2e-4
    head_learning_rate: float = 5e-4
    weight_decay: float = 0.01
    warmup_ratio: float = 0.1
    max_grad_norm: float = 1.0
    num_workers: int = 0
    log_every_steps: int = 10
    calibrate_on_select: bool = True


@dataclass
class DataConfig:
    train_path: str = "data/train.jsonl"
    select_path: str = "data/select.jsonl"
    test_path: str = "data/test.jsonl"


@dataclass
class ExperimentConfig:
    model: ModelConfig = field(default_factory=ModelConfig)
    lora: LoraConfigSettings = field(default_factory=LoraConfigSettings)
    loss: LossConfig = field(default_factory=LossConfig)
    training: TrainingConfig = field(default_factory=TrainingConfig)
    data: DataConfig = field(default_factory=DataConfig)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save_yaml(self, path: str | Path) -> None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(yaml.safe_dump(self.to_dict(), sort_keys=False), encoding="utf-8")


def _merge_dataclass(cls, raw: Dict[str, Any] | None):
    if not raw:
        return cls()
    valid_fields = set(cls.__dataclass_fields__.keys())
    unknown = set(raw.keys()) - valid_fields
    if unknown:
        raise ValueError(f"Unknown keys for {cls.__name__}: {sorted(unknown)}")
    return cls(**raw)


def load_config(path: str | Path) -> ExperimentConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return ExperimentConfig(
        model=_merge_dataclass(ModelConfig, raw.get("model")),
        lora=_merge_dataclass(LoraConfigSettings, raw.get("lora")),
        loss=_merge_dataclass(LossConfig, raw.get("loss")),
        training=_merge_dataclass(TrainingConfig, raw.get("training")),
        data=_merge_dataclass(DataConfig, raw.get("data")),
    )

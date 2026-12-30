"""Backbone loader supporting Qwen/Qwen3.5-2B (pure text tower in bf16) and generic HF backbones."""

from __future__ import annotations

import gc
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Set

import torch
import torch.nn as nn

from ..config import LoraConfigSettings, ModelConfig


@dataclass
class LoadedBackbone:
    backbone: nn.Module
    hidden_size: int
    lm_head: Optional[nn.Module] = None
    is_peft: bool = False


def resolve_dtype(name: str) -> torch.dtype:
    mapping = {
        "bfloat16": torch.bfloat16,
        "bf16": torch.bfloat16,
        "float16": torch.float16,
        "fp16": torch.float16,
        "float32": torch.float32,
        "fp32": torch.float32,
    }
    key = name.lower()
    if key not in mapping:
        raise ValueError(f"Unsupported dtype '{name}'. Expected one of {sorted(mapping)}.")
    return mapping[key]


def load_tokenizer(name_or_path: str | Path) -> Any:
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(name_or_path))
    if tokenizer.pad_token_id is None:
        if tokenizer.eos_token is not None:
            tokenizer.pad_token = tokenizer.eos_token
        else:
            tokenizer.add_special_tokens({"pad_token": "[PAD]"})
    tokenizer.padding_side = "right"
    return tokenizer


def _infer_hidden_size(config: Any) -> int:
    if hasattr(config, "text_config") and getattr(config.text_config, "hidden_size", None):
        return int(config.text_config.hidden_size)
    if getattr(config, "hidden_size", None):
        return int(config.hidden_size)
    if getattr(config, "d_model", None):
        return int(config.d_model)
    raise ValueError(f"Could not infer hidden_size from config: {type(config).__name__}")


def _load_raw_hf_model(model_cfg: ModelConfig, torch_dtype: torch.dtype) -> TupleModel:
    from transformers import AutoConfig, AutoModel, AutoModelForCausalLM

    hf_config = AutoConfig.from_pretrained(model_cfg.name_or_path)
    hidden_size = _infer_hidden_size(hf_config)
    load_kwargs = {"dtype": torch_dtype}
    if model_cfg.attn_implementation:
        load_kwargs["attn_implementation"] = model_cfg.attn_implementation

    is_multimodal = hasattr(hf_config, "text_config") or getattr(hf_config, "model_type", "").startswith("qwen3_5")

    full_model = None
    if is_multimodal:
        try:
            from transformers import AutoModelForImageTextToText

            full_model = AutoModelForImageTextToText.from_pretrained(model_cfg.name_or_path, **load_kwargs)
        except Exception:
            # Older transformers versions use torch_dtype instead of dtype.
            compat_kwargs = {("torch_dtype" if k == "dtype" else k): v for k, v in load_kwargs.items()}
            from transformers import AutoModelForImageTextToText

            full_model = AutoModelForImageTextToText.from_pretrained(model_cfg.name_or_path, **compat_kwargs)
    else:
        try:
            full_model = AutoModelForCausalLM.from_pretrained(model_cfg.name_or_path, **load_kwargs)
        except Exception:
            try:
                compat_kwargs = {("torch_dtype" if k == "dtype" else k): v for k, v in load_kwargs.items()}
                full_model = AutoModelForCausalLM.from_pretrained(model_cfg.name_or_path, **compat_kwargs)
            except Exception:
                full_model = AutoModel.from_pretrained(model_cfg.name_or_path, **load_kwargs)

    return full_model, hidden_size


TupleModel = tuple[nn.Module, int]


def _extract_text_backbone(
    full_model: nn.Module,
    drop_vision_tower: bool,
    keep_lm_head: bool,
) -> tuple[nn.Module, Optional[nn.Module]]:
    """Extract the pure text transformer and optional lm_head, discarding unused VLM vision towers."""
    lm_head: Optional[nn.Module] = getattr(full_model, "lm_head", None) if keep_lm_head else None

    # Qwen3.5ForConditionalGeneration / multimodal VLM structure: full_model.model.language_model
    inner = getattr(full_model, "model", None)
    if inner is not None and hasattr(inner, "language_model"):
        backbone = inner.language_model
        if drop_vision_tower and hasattr(inner, "visual"):
            del inner.visual
        if not keep_lm_head and hasattr(full_model, "lm_head"):
            del full_model.lm_head
        del full_model
        gc.collect()
        return backbone, lm_head

    # Standard CausalLM structure: full_model.model (Qwen2/3, Llama, Gemma, Mistral)
    if inner is not None and lm_head is not None:
        return inner, lm_head

    # Pure encoder (DeBERTa, ModernBERT, ChronoBERT)
    return full_model, None


def _available_linear_leaf_names(module: nn.Module) -> Set[str]:
    names: Set[str] = set()
    for full_name, sub in module.named_modules():
        if isinstance(sub, nn.Linear):
            names.add(full_name.rsplit(".", 1)[-1])
    return names


def apply_lora_to_backbone(
    backbone: nn.Module,
    lora_cfg: LoraConfigSettings,
    adapter_path: Optional[str | Path] = None,
) -> nn.Module:
    from peft import LoraConfig, PeftModel, get_peft_model

    if adapter_path is not None:
        return PeftModel.from_pretrained(backbone, str(adapter_path), is_trainable=False)

    available = _available_linear_leaf_names(backbone)
    matched: List[str] = [m for m in lora_cfg.target_modules if m in available]
    if not matched:
        raise ValueError(
            f"None of configured LoRA target_modules {lora_cfg.target_modules} matched backbone linear layers. "
            f"Available leaf names sample: {sorted(available)[:20]}"
        )

    peft_config = LoraConfig(
        r=lora_cfg.r,
        lora_alpha=lora_cfg.alpha,
        lora_dropout=lora_cfg.dropout,
        bias="none",
        target_modules=matched,
    )
    return get_peft_model(backbone, peft_config)


def load_backbone(
    model_cfg: ModelConfig,
    lora_cfg: Optional[LoraConfigSettings] = None,
    keep_lm_head: bool = True,
    adapter_path: Optional[str | Path] = None,
    trainable: bool = True,
) -> LoadedBackbone:
    """Load an unquantized backbone (bf16 by default) with optional LoRA adapter."""
    torch_dtype = resolve_dtype(model_cfg.dtype)
    full_model, hidden_size = _load_raw_hf_model(model_cfg, torch_dtype=torch_dtype)
    backbone, lm_head = _extract_text_backbone(
        full_model,
        drop_vision_tower=model_cfg.drop_vision_tower,
        keep_lm_head=keep_lm_head,
    )

    if hasattr(backbone, "config") and hasattr(backbone.config, "use_cache"):
        backbone.config.use_cache = False

    # Freeze lm_head when present: it only acts as a train-only teacher-rationale regularizer.
    if lm_head is not None:
        for param in lm_head.parameters():
            param.requires_grad = False

    is_peft = False
    if adapter_path is not None:
        backbone = apply_lora_to_backbone(backbone, lora_cfg or LoraConfigSettings(), adapter_path=adapter_path)
        is_peft = True
    elif lora_cfg is not None and lora_cfg.enabled:
        backbone = apply_lora_to_backbone(backbone, lora_cfg)
        is_peft = True

    if trainable and model_cfg.gradient_checkpointing:
        ckpt_fn = getattr(backbone, "activation_checkpointing_enable", None) or getattr(
            backbone, "gradient_checkpointing_enable", None
        )
        if ckpt_fn is not None:
            try:
                ckpt_fn(gradient_checkpointing_kwargs={"use_reentrant": False})
            except TypeError:
                ckpt_fn()
            if is_peft and hasattr(backbone, "enable_input_require_grads"):
                backbone.enable_input_require_grads()

    return LoadedBackbone(
        backbone=backbone,
        hidden_size=hidden_size,
        lm_head=lm_head,
        is_peft=is_peft,
    )

"""CLI: train Qwen/Qwen3.5-2B (or configured backbone) student model in pure bf16 LoRA.

Example:
    python scripts/train.py --config configs/qwen3_5_2b_bf16.yaml
"""

from __future__ import annotations

import argparse
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from ai_disclosure_student.config import load_config
from ai_disclosure_student.data import ClassificationBatchCollator, DisclosureRecordDataset, read_jsonl
from ai_disclosure_student.model import AIDisclosureStudent, load_tokenizer
from ai_disclosure_student.training import StudentTrainer


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/qwen3_5_2b_bf16.yaml", help="Path to YAML experiment config")
    ap.add_argument("--output-dir", help="Optional override for training.output_dir")
    ap.add_argument("--epochs", type=int, help="Optional override for training.epochs")
    ap.add_argument("--allow-cpu", action="store_true", help="Explicitly allow CPU training when CUDA is unavailable")
    args = ap.parse_args()

    if not torch.cuda.is_available() and not args.allow_cpu:
        raise RuntimeError(
            f"CUDA is not available (torch={torch.__version__}, torch.version.cuda={torch.version.cuda}). "
            "Refusing to fall back to CPU. Install a CUDA PyTorch wheel or pass --allow-cpu to override."
        )

    cfg = load_config(args.config)
    if args.output_dir:
        cfg.training.output_dir = args.output_dir
    if args.epochs is not None:
        cfg.training.epochs = args.epochs

    tokenizer = load_tokenizer(cfg.model.name_or_path)
    include_why = cfg.loss.why_lm_weight > 0.0

    train_records = read_jsonl(cfg.data.train_path)
    select_records = read_jsonl(cfg.data.select_path)
    test_path = Path(cfg.data.test_path)
    test_records = read_jsonl(test_path) if test_path.exists() else None

    train_ds = DisclosureRecordDataset(
        train_records,
        tokenizer=tokenizer,
        max_input_length=cfg.model.max_input_length,
        include_why=include_why,
        max_why_length=cfg.model.max_why_length,
        labeled=True,
    )
    select_ds = DisclosureRecordDataset(
        select_records,
        tokenizer=tokenizer,
        max_input_length=cfg.model.max_input_length,
        include_why=False,
        labeled=True,
    )
    test_ds = (
        DisclosureRecordDataset(
            test_records,
            tokenizer=tokenizer,
            max_input_length=cfg.model.max_input_length,
            include_why=False,
            labeled=True,
        )
        if test_records
        else None
    )

    collator = ClassificationBatchCollator(pad_token_id=tokenizer.pad_token_id)
    pin_mem = torch.cuda.is_available()
    train_loader = DataLoader(
        train_ds,
        batch_size=cfg.training.batch_size,
        shuffle=True,
        num_workers=cfg.training.num_workers,
        collate_fn=collator,
        pin_memory=pin_mem,
    )
    select_loader = DataLoader(
        select_ds,
        batch_size=cfg.training.eval_batch_size,
        shuffle=False,
        num_workers=cfg.training.num_workers,
        collate_fn=collator,
        pin_memory=pin_mem,
    )
    test_loader = (
        DataLoader(
            test_ds,
            batch_size=cfg.training.eval_batch_size,
            shuffle=False,
            num_workers=cfg.training.num_workers,
            collate_fn=collator,
            pin_memory=pin_mem,
        )
        if test_ds is not None
        else None
    )

    print(
        f"Loading {cfg.model.name_or_path} ({cfg.model.dtype}, LoRA={cfg.lora.enabled}, "
        f"why_distill={include_why}) | train={len(train_ds)}, select={len(select_ds)}, "
        f"test={len(test_ds) if test_ds is not None else 0}"
    )
    student = AIDisclosureStudent.from_config(cfg)
    if student.is_peft and hasattr(student.backbone, "print_trainable_parameters"):
        student.backbone.print_trainable_parameters()

    trainer = StudentTrainer(
        model=student,
        tokenizer=tokenizer,
        cfg=cfg,
        train_loader=train_loader,
        select_loader=select_loader,
        test_loader=test_loader,
        allow_cpu=args.allow_cpu,
    )
    trainer.fit()


if __name__ == "__main__":
    main()

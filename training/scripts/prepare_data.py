"""CLI: build company-grouped train/select/test JSONL splits from evals/ or teacher labels.

Examples:
    # Bootstrap from existing 50-filing judge labels in ../evals/
    python scripts/prepare_data.py --evals-dir ../evals --out-dir data

    # Or merge teacher batch labels with build_records.py inputs
    python scripts/prepare_data.py --inputs teacher/records.jsonl --labels teacher/labels.jsonl --out-dir data
"""

from __future__ import annotations

import argparse
import json

from ai_disclosure_student.data.prepare_evals import (
    group_stratified_split,
    load_evals_judge_records,
    merge_records_with_labels,
    save_splits,
)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evals-dir", help="Path to repo evals/ folder containing <filing>/input.jsonl + judge.json")
    ap.add_argument("--inputs", help="Path to unlabeled records.jsonl from build_records.py")
    ap.add_argument("--labels", help="Path to teacher labels.jsonl matching --inputs")
    ap.add_argument("--out-dir", default="data", help="Output directory for train/select/test.jsonl")
    ap.add_argument("--train-ratio", type=float, default=0.70)
    ap.add_argument("--select-ratio", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    records = []
    if args.evals_dir:
        eval_rows = load_evals_judge_records(args.evals_dir)
        print(f"Loaded {len(eval_rows)} judged sentences from {args.evals_dir}")
        records.extend(eval_rows)
    if args.inputs and args.labels:
        teacher_rows = merge_records_with_labels(args.inputs, args.labels)
        print(f"Loaded {len(teacher_rows)} teacher-labeled sentences from {args.labels}")
        records.extend(teacher_rows)

    if not records:
        ap.error("Provide --evals-dir and/or both --inputs and --labels.")

    train_rows, select_rows, test_rows = group_stratified_split(
        records,
        train_ratio=args.train_ratio,
        select_ratio=args.select_ratio,
        seed=args.seed,
    )
    summary = save_splits(args.out_dir, train_rows, select_rows, test_rows)
    print(f"Wrote splits to {args.out_dir}: train={len(train_rows)}, select={len(select_rows)}, test={len(test_rows)}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

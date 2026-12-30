"""CLI: generate teacher labels via Anthropic Message Batches API with prompt caching.

Requires ANTHROPIC_API_KEY in the environment.

Examples:
    python scripts/label_with_teacher.py submit --records unlabeled.jsonl --skill-dir ../ai-disclosure-classifier
    python scripts/label_with_teacher.py collect --batch-id msgbatch_... --records unlabeled.jsonl --out teacher_labels.jsonl
"""

from __future__ import annotations

import argparse
import json

from ai_disclosure_student.teacher import (
    DEFAULT_TEACHER_MODEL,
    collect_batch_results,
    submit_teacher_batch,
)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_sub = sub.add_parser("submit", help="Submit a Message Batches API labeling job")
    p_sub.add_argument("--records", required=True, help="Unlabeled records.jsonl from build_records.py")
    p_sub.add_argument("--skill-dir", default="../ai-disclosure-classifier", help="Path to ai-disclosure-classifier/")
    p_sub.add_argument("--model", default=DEFAULT_TEACHER_MODEL, help="Pinned Anthropic teacher model snapshot")
    p_sub.add_argument("--records-per-request", type=int, default=20)
    p_sub.add_argument("--max-tokens", type=int, default=4096)

    p_col = sub.add_parser("collect", help="Download and validate completed batch results")
    p_col.add_argument("--batch-id", required=True)
    p_col.add_argument("--records", required=True)
    p_col.add_argument("--out", required=True, help="Validated teacher labels JSONL")
    p_col.add_argument("--rejected-out", default=None, help="Optional JSONL of rejected/missing rows to rerun")

    args = ap.parse_args()
    if args.cmd == "submit":
        info = submit_teacher_batch(
            records_jsonl=args.records,
            skill_dir=args.skill_dir,
            model=args.model,
            records_per_request=args.records_per_request,
            max_tokens=args.max_tokens,
        )
        print(json.dumps(info, indent=2))
    else:
        info = collect_batch_results(
            batch_id=args.batch_id,
            records_jsonl=args.records,
            out_labels_jsonl=args.out,
            out_rejected_jsonl=args.rejected_out,
        )
        print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()

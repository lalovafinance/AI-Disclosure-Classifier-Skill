"""CLI: run fast head-only student inference on build_records.py JSONL output.

The resulting labels.jsonl feeds directly into ../ai-disclosure-classifier/scripts/company_measures.py.

Example:
    python scripts/predict.py --checkpoint runs/qwen3_5_2b_bf16/best_checkpoint \
        --records records.jsonl --out labels.jsonl --uncertain-out uncertain.jsonl
"""

from __future__ import annotations

import argparse
import json

from ai_disclosure_student.inference import StudentPredictor


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--checkpoint", required=True, help="Path to saved student best_checkpoint directory")
    ap.add_argument("--records", required=True, help="Path to records.jsonl from build_records.py")
    ap.add_argument("--out", required=True, help="Output path for company_measures.py-compatible labels.jsonl")
    ap.add_argument("--uncertain-out", help="Optional JSONL path for low-confidence / inconsistent sentences")
    ap.add_argument("--confidence-threshold", type=float, default=0.75)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--device", default=None, help="cuda or cpu (default: auto)")
    args = ap.parse_args()

    predictor = StudentPredictor(
        checkpoint_dir=args.checkpoint,
        device=args.device,
        batch_size=args.batch_size,
    )
    summary = predictor.predict_file(
        records_jsonl=args.records,
        out_labels_jsonl=args.out,
        out_uncertain_jsonl=args.uncertain_out,
        confidence_threshold=args.confidence_threshold,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

"""Teacher labeling via Anthropic Message Batches API with prompt caching on SKILL.md + examples.md.

Why this beats Claude Code headless runs for dataset generation:
  - 50% Message Batches API discount + prompt caching on the ~9k-token skill+examples prompt
  - Zero ~60k-token Claude Code harness overhead per filing
  - Batches multiple sentence records per request while validating every returned id, enum, and prob sum
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from ..data.dataset import read_jsonl, write_jsonl
from ..schema import CLASSES, KINDS, OWNERS, TIMINGS, is_rule_consistent

# Pin a specific dated Sonnet snapshot available on your Anthropic account (see evals/POOLED_REPORT.md).
DEFAULT_TEACHER_MODEL = "claude-sonnet-4-6"


def _strip_frontmatter(markdown_text: str) -> str:
    if markdown_text.startswith("---"):
        parts = markdown_text.split("---", 2)
        if len(parts) == 3:
            return parts[2].lstrip()
    return markdown_text


def build_system_prompt(skill_dir: str | Path) -> str:
    """Concatenate SKILL.md body + references/examples.md into the canonical labeling system prompt."""
    root = Path(skill_dir)
    skill_md = _strip_frontmatter((root / "SKILL.md").read_text(encoding="utf-8"))
    examples_md = (root / "references" / "examples.md").read_text(encoding="utf-8")
    return (
        skill_md.strip()
        + "\n\n---\n\n# Worked Examples\n\n"
        + examples_md.strip()
        + "\n\n---\n\nYou are running in **Labeling** mode. "
        "For every input JSON record below, output exactly one JSON object per line (JSONL) "
        "matching the Step 5 schema and nothing else (no markdown code fences, no commentary)."
    )


def validate_teacher_output(obj: Dict[str, Any], expected_ids: set[str]) -> Tuple[bool, str]:
    """Validate one teacher JSON object against output_schema.json and SKILL.md contracts."""
    rec_id = obj.get("id")
    if rec_id not in expected_ids:
        return False, f"unexpected id: {rec_id}"
    if obj.get("owner") not in OWNERS:
        return False, f"invalid owner: {obj.get('owner')}"
    if obj.get("timing") not in TIMINGS:
        return False, f"invalid timing: {obj.get('timing')}"
    if obj.get("kind") not in KINDS:
        return False, f"invalid kind: {obj.get('kind')}"
    if obj.get("label") not in CLASSES:
        return False, f"invalid label: {obj.get('label')}"
    if not isinstance(obj.get("concrete"), bool):
        return False, "concrete must be boolean"

    probs = obj.get("probs")
    if not isinstance(probs, dict) or set(probs.keys()) != set(CLASSES):
        return False, "probs must cover all 6 classes"
    total = sum(float(probs[c]) for c in CLASSES)
    if abs(total - 1.0) > 0.02:
        return False, f"probs sum to {total:.4f}, expected 1.0"
    top_cls = max(CLASSES, key=lambda c: float(probs[c]))
    if top_cls != obj["label"]:
        return False, f"label {obj['label']} != argmax(probs) {top_cls}"
    if not is_rule_consistent(obj["owner"], obj["timing"], obj["kind"], obj["label"]):
        return False, f"label {obj['label']} inconsistent with ({obj['owner']}, {obj['timing']}, {obj['kind']})"
    return True, ""


def _chunk(items: List[Dict[str, Any]], size: int) -> Iterable[List[Dict[str, Any]]]:
    for idx in range(0, len(items), size):
        yield items[idx : idx + size]


def _extract_json_objects(text: str) -> List[Dict[str, Any]]:
    cleaned = re.sub(r"^```(?:json|jsonl)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE)
    objs: List[Dict[str, Any]] = []
    for line in cleaned.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            parsed = json.loads(s)
            if isinstance(parsed, dict):
                objs.append(parsed)
            elif isinstance(parsed, list):
                objs.extend(x for x in parsed if isinstance(x, dict))
        except json.JSONDecodeError:
            continue
    return objs


def submit_teacher_batch(
    records_jsonl: str | Path,
    skill_dir: str | Path,
    model: str = DEFAULT_TEACHER_MODEL,
    records_per_request: int = 20,
    max_tokens: int = 4096,
    temperature: float = 0.0,
) -> Dict[str, Any]:
    """Submit an Anthropic Message Batches API job with ephemeral prompt caching on the skill text."""
    import anthropic

    records = read_jsonl(records_jsonl)
    system_text = build_system_prompt(skill_dir)
    requests = []

    for chunk_idx, chunk_rows in enumerate(_chunk(records, records_per_request)):
        payload_lines = [
            json.dumps(
                {k: r.get(k, "") for k in ("id", "target", "prev", "next", "subheading")},
                ensure_ascii=False,
            )
            for r in chunk_rows
        ]
        user_msg = "\n".join(payload_lines)
        requests.append(
            {
                "custom_id": f"chunk-{chunk_idx:06d}",
                "params": {
                    "model": model,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "system": [
                        {
                            "type": "text",
                            "text": system_text,
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                    "messages": [{"role": "user", "content": user_msg}],
                },
            }
        )

    client = anthropic.Anthropic()
    batch = client.messages.batches.create(requests=requests)
    return {
        "batch_id": batch.id,
        "model": model,
        "n_records": len(records),
        "n_requests": len(requests),
        "processing_status": batch.processing_status,
    }


def collect_batch_results(
    batch_id: str,
    records_jsonl: str | Path,
    out_labels_jsonl: str | Path,
    out_rejected_jsonl: str | Path | None = None,
) -> Dict[str, Any]:
    """Download completed batch outputs, validate every label, and write clean JSONL for training."""
    import anthropic

    records = read_jsonl(records_jsonl)
    expected_ids = {str(r["id"]) for r in records}
    valid_by_id: Dict[str, Dict[str, Any]] = {}
    rejected: List[Dict[str, Any]] = []

    client = anthropic.Anthropic()
    for entry in client.messages.batches.results(batch_id):
        result = entry.result
        if result.type != "succeeded":
            rejected.append({"custom_id": entry.custom_id, "error": str(result.type)})
            continue

        text_parts = [block.text for block in result.message.content if getattr(block, "type", None) == "text"]
        for obj in _extract_json_objects("\n".join(text_parts)):
            ok, reason = validate_teacher_output(obj, expected_ids)
            if ok and obj["id"] not in valid_by_id:
                valid_by_id[obj["id"]] = obj
            else:
                rejected.append({"custom_id": entry.custom_id, "reason": reason or "duplicate", "raw": obj})

    ordered_valid = [valid_by_id[r["id"]] for r in records if r["id"] in valid_by_id]
    missing_ids = [r["id"] for r in records if r["id"] not in valid_by_id]

    write_jsonl(out_labels_jsonl, ordered_valid)
    if out_rejected_jsonl is not None:
        write_jsonl(out_rejected_jsonl, rejected + [{"missing_id": mid} for mid in missing_ids])

    return {
        "batch_id": batch_id,
        "expected": len(records),
        "valid": len(ordered_valid),
        "missing": len(missing_ids),
        "rejected_items": len(rejected),
        "out_labels": str(out_labels_jsonl),
    }

"""Data formatting, PyTorch datasets, and eval-corpus preparation."""

from .dataset import ClassificationBatchCollator, DisclosureRecordDataset, read_jsonl, write_jsonl
from .formatting import EncodedRecord, encode_record, format_record_segments

__all__ = [
    "ClassificationBatchCollator",
    "DisclosureRecordDataset",
    "EncodedRecord",
    "encode_record",
    "format_record_segments",
    "read_jsonl",
    "write_jsonl",
]

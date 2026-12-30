"""Anthropic Message Batches API teacher distillation pipeline."""

from .batch_label import (
    DEFAULT_TEACHER_MODEL,
    build_system_prompt,
    collect_batch_results,
    submit_teacher_batch,
    validate_teacher_output,
)

__all__ = [
    "DEFAULT_TEACHER_MODEL",
    "build_system_prompt",
    "collect_batch_results",
    "submit_teacher_batch",
    "validate_teacher_output",
]

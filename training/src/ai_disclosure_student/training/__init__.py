"""Distillation loss functions, calibration, evaluation metrics, and training loop."""

from .calibration import CalibrationResult, fit_temperature_calibration
from .losses import DisclosureDistillationLoss, LossBreakdown
from .metrics import EvalSummary, compute_eval_metrics
from .trainer import StudentTrainer

__all__ = [
    "CalibrationResult",
    "DisclosureDistillationLoss",
    "EvalSummary",
    "LossBreakdown",
    "StudentTrainer",
    "compute_eval_metrics",
    "fit_temperature_calibration",
]

"""Single-forward-pass batched inference emitting company_measures.py-compatible labels.jsonl."""

from .predictor import PredictionResult, StudentPredictor

__all__ = ["PredictionResult", "StudentPredictor"]

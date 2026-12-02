"""Small scam classifier used as ONE extra signal in the scam helper (planner Phase 10).

TF-IDF (word + character n-grams) + Logistic Regression, trained on real public
data (scripts/train_scam_classifier.py). Character n-grams help with Hinglish
spelling variants. The model is a single sklearn Pipeline saved with joblib.

This module only LOADS and predicts; training lives in the script. If the model
file is missing, available() is False and the bot behaves exactly as before.
"""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from src.core import config

log = logging.getLogger(__name__)

MODEL_PATH = config.ROOT / "models" / "scam_classifier.joblib"


@lru_cache(maxsize=1)
def _load():
    """Load the pipeline once (cached). Returns None if there is no model."""
    if not MODEL_PATH.exists():
        return None
    try:
        import joblib
        return joblib.load(MODEL_PATH)
    except Exception:
        log.warning("could not load the scam classifier at %s", MODEL_PATH, exc_info=True)
        return None


def available() -> bool:
    return _load() is not None


def scam_probability(text: str) -> float:
    """P(scam) for a message, 0.0 if the model is missing or on any error."""
    model = _load()
    if model is None or not (text or "").strip():
        return 0.0
    try:
        classes = list(model.classes_)
        proba = model.predict_proba([text])[0]
        return float(proba[classes.index("scam")]) if "scam" in classes else 0.0
    except Exception:
        log.warning("scam classifier prediction failed", exc_info=True)
        return 0.0


def reset_cache() -> None:
    """Forget the loaded model (after retraining, or in tests)."""
    _load.cache_clear()

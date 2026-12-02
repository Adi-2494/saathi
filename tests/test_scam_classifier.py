"""Tests for the Phase 10 scam classifier wiring. No training, no Claude.
The classifier is faked so tests don't depend on a trained model file."""
import pytest

from src.core import config
from src.helpers import scam
from ml import scam_classifier


@pytest.fixture
def fake_model(monkeypatch):
    """Pretend the classifier returns a chosen probability."""
    state = {"prob": 0.0}
    monkeypatch.setattr(scam_classifier, "scam_probability", lambda text: state["prob"])
    monkeypatch.setattr(config, "SCAM_CLASSIFIER_THRESHOLD", 0.75)
    return state


def test_classifier_off_by_default_adds_no_signal(fake_model, monkeypatch):
    monkeypatch.setattr(config, "SCAM_CLASSIFIER", False)
    fake_model["prob"] = 0.99
    # use_classifier follows config (off) -> no ml_scam signal
    assert scam.classifier_signal("win money now") is None


def test_classifier_signal_only_when_confident(fake_model, monkeypatch):
    monkeypatch.setattr(config, "SCAM_CLASSIFIER", True)
    fake_model["prob"] = 0.9
    sig = scam.classifier_signal("free prize click here")
    assert sig and sig[0] == "ml_scam" and "90%" in sig[1]
    fake_model["prob"] = 0.5                      # below threshold
    assert scam.classifier_signal("hello friend") is None


def test_use_classifier_override_adds_signal_to_analyze(fake_model, monkeypatch):
    # Claude unavailable -> analyze relies on rules; the ML signal still raises risk.
    monkeypatch.setattr(scam.llm, "ask_claude", lambda *a, **k: None)
    monkeypatch.setattr(config, "SCAM_CLASSIFIER", False)
    fake_model["prob"] = 0.95
    without = scam.analyze("just some neutral text", {}, "en", use_classifier=False)
    with_ml = scam.analyze("just some neutral text", {}, "en", use_classifier=True)
    assert "ml_scam" not in without.signals
    assert "ml_scam" in with_ml.signals
    # one extra signal nudges risk up from none
    assert scam._RISK_ORDER[with_ml.risk] >= scam._RISK_ORDER[without.risk]


def test_missing_model_means_zero_probability(monkeypatch, tmp_path):
    monkeypatch.setattr(scam_classifier, "MODEL_PATH", tmp_path / "nope.joblib")
    scam_classifier.reset_cache()
    assert scam_classifier.available() is False
    assert scam_classifier.scam_probability("anything") == 0.0
    scam_classifier.reset_cache()


def test_build_pipeline_trains_and_predicts():
    # tiny smoke test of the real pipeline (no file I/O)
    from scripts.train_scam_classifier import build_pipeline
    X = ["win free prize money now click link", "claim your lottery reward urgently",
         "send OTP to verify account", "hey are we meeting for lunch today",
         "happy birthday see you soon", "the meeting is at 5pm tomorrow"]
    y = ["scam", "scam", "scam", "normal", "normal", "normal"]
    pipe = build_pipeline().fit(X, y)
    classes = list(pipe.classes_)
    p_scam = pipe.predict_proba(["free lottery prize click now"])[0][classes.index("scam")]
    assert p_scam > 0.5

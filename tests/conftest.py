"""Shared test setup: tests never reach a real AI (Claude or the local Ollama)."""
import pytest

from src.core import config, llm


@pytest.fixture(autouse=True)
def _no_real_ai(monkeypatch):
    # The Ollama backup is off unless a test turns it on (and fakes it).
    monkeypatch.setattr(config, "OLLAMA_FALLBACK", False)
    # A simulated usage limit in one test must not pause Claude for the next.
    monkeypatch.setattr(llm, "_claude_paused_until", 0.0)
    llm._last_failure.update(kind=None, at=0.0)

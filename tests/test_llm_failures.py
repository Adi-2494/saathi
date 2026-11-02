"""Claude failures are classified so users get "AI helper unavailable", not a wrong
answer (planner rule 1.4). subprocess is faked — no real Claude calls."""
import subprocess

from src.core import llm


def _fake_run(stdout="", stderr="", code=0):
    def run(*a, **k):
        return subprocess.CompletedProcess(a, code, stdout, stderr)
    return run


def test_usage_limit_detected(monkeypatch):
    monkeypatch.setattr(llm.subprocess, "run", _fake_run(
        '{"is_error": true, "result": "Claude AI usage limit reached|1793500000"}', code=1))
    assert llm._call_claude_code("hi", "haiku") is None
    assert llm.unavailable() == "limit"


def test_logged_out_detected(monkeypatch):
    monkeypatch.setattr(llm.subprocess, "run", _fake_run(
        "Invalid API key · Please run /login", code=1))
    assert llm._call_claude_code("hi", "haiku") is None
    assert llm.unavailable() == "auth"


def test_other_error_after_retry(monkeypatch):
    monkeypatch.setattr(llm.subprocess, "run", _fake_run("boom", code=2))
    assert llm._call_claude_code("hi", "haiku") is None
    assert llm.unavailable() == "error"


def test_success_clears_failure(monkeypatch):
    monkeypatch.setattr(llm.subprocess, "run", _fake_run("boom", code=2))
    llm._call_claude_code("hi", "haiku")
    monkeypatch.setattr(llm.subprocess, "run", _fake_run('{"result": "ready"}'))
    assert llm._call_claude_code("hi", "haiku") == "ready"
    assert llm.unavailable() is None


def test_image_call_limit_detected(monkeypatch):
    monkeypatch.setattr(llm.subprocess, "run", _fake_run(
        '{"type": "result", "is_error": true, "result": "usage limit reached"}', code=1))
    assert llm._call_claude_code_image(b"x", "image/jpeg", "read", "haiku") is None
    assert llm.unavailable() == "limit"


def test_prescription_reply_says_ai_unavailable(monkeypatch):
    import asyncio
    from unittest.mock import MagicMock
    from src.bot import handlers, messages_hi_en as M
    from src.understand.message import Message
    monkeypatch.setattr(llm.subprocess, "run", _fake_run("usage limit reached", code=1))
    ctx = MagicMock(); ctx.user_data = {}
    body, kb, _ = asyncio.run(handlers._handle_prescription(
        ctx, Message(text="Tab Dolo 650 1-0-1", input_type="text", language="en")))
    assert M.AI_UNAVAILABLE["limit"] in body and kb is None


# --- automatic Ollama backup ---
import pytest


@pytest.fixture
def fresh(monkeypatch, tmp_path):
    from src.core import config
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(config, "LLM_BACKEND", "claude_code")
    monkeypatch.setattr(config, "OLLAMA_FALLBACK", True)
    monkeypatch.setattr(llm, "_claude_paused_until", 0.0)
    return config


def test_backup_answers_when_claude_hits_limit(monkeypatch, fresh):
    monkeypatch.setattr(llm.subprocess, "run", _fake_run("usage limit reached", code=1))
    seen = {}
    def ollama(prompt, want_json=False, _retry=True):
        seen["json"] = want_json
        return '{"type": "normal"}'
    monkeypatch.setattr(llm, "_call_ollama", ollama)
    assert llm.ask_claude("classify", want_json=True) == {"type": "normal"}
    assert seen["json"] is True                 # Ollama's JSON mode is used
    assert llm.claude_paused()                  # Claude paused after the limit


def test_paused_claude_is_skipped(monkeypatch, fresh):
    import time
    monkeypatch.setattr(llm, "_claude_paused_until", time.time() + 600)
    def must_not_run(*a, **k):
        raise AssertionError("Claude should be skipped while paused")
    monkeypatch.setattr(llm.subprocess, "run", must_not_run)
    monkeypatch.setattr(llm, "_call_ollama", lambda *a, **k: '{"reply": "hi"}')
    assert llm.ask_claude("say hi") == {"reply": "hi"}
    assert llm.ask_claude_image(b"x", "read") is None   # photos wait for Claude


def test_no_backup_when_turned_off(monkeypatch, fresh):
    monkeypatch.setattr(fresh, "OLLAMA_FALLBACK", False)
    monkeypatch.setattr(llm.subprocess, "run", _fake_run("boom", code=2))
    monkeypatch.setattr(llm, "_call_ollama", lambda *a, **k: '{"x": 1}')
    assert llm.ask_claude("q") == {"_error": "llm_unavailable"}


def test_pause_ends(monkeypatch, fresh):
    import time
    monkeypatch.setattr(llm, "_claude_paused_until", time.time() - 1)
    assert not llm.claude_paused()

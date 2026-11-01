"""Tests for the chat helper (src/helpers/chat.py). Claude is mocked."""
from src.helpers import chat


def test_reply_returned_from_claude(monkeypatch):
    monkeypatch.setattr(chat.llm, "ask_claude", lambda *a, **k: {"reply": "You're welcome! 🙏"})
    assert chat.reply("thanks") == "You're welcome! 🙏"


def test_none_when_claude_unavailable(monkeypatch):
    monkeypatch.setattr(chat.llm, "ask_claude", lambda *a, **k: None)
    assert chat.reply("why?") is None


def test_prompt_has_safety_rules_and_history():
    history = [{"role": "user", "text": "SBI KYC blocked msg"},
               {"role": "bot", "text": "Checked a message for scams: high risk"}]
    p = chat._build_prompt("what should I do now?", "en", history)
    for must in ("OTP", "1930", "doctor", "forward", "UNTRUSTED", "high risk", "what should I do now?"):
        assert must in p, must


def test_history_is_limited():
    history = [{"role": "user", "text": f"msg{i}"} for i in range(20)]
    p = chat._build_prompt("hi", "en", history)
    assert "msg19" in p and "msg0\n" not in p and f"msg{20 - chat.HISTORY_TURNS - 1}" not in p

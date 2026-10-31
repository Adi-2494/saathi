"""Tests for bot reply wording (src/bot/messages_hi_en.py) — no Claude calls."""
from src.bot import messages_hi_en as M
from src.helpers.scam import ScamResult


def _reply(risk):
    return M.scam_reply(ScamResult(risk=risk, scam_type="other", confidence=0.9), "en")


def test_report_line_only_for_real_scams():
    assert "1930" in _reply("high") and "1930" in _reply("medium")


def test_no_report_line_for_safe_messages():
    assert "1930" not in _reply("none") and "1930" not in _reply("low")

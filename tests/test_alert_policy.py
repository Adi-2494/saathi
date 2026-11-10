"""Tests for family linking + alert policy v1 (Phase 7). No Telegram, no Claude."""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.core import config, store
from src.family import alert_policy as P
from src.family import linking, notifier

S = P.DEFAULT_SETTINGS


# --- the policy rules (every one) ---
def test_high_risk_scam_alerts():
    assert P.decide_scam("high", 0.9, S).alert


def test_medium_risk_low_confidence_alerts():
    d = P.decide_scam("medium", 0.45, S)
    assert d.alert and "0.45" in d.reason


def test_medium_risk_confident_does_not_alert():
    assert not P.decide_scam("medium", 0.8, S).alert


def test_low_and_none_do_not_alert():
    assert not P.decide_scam("low", 0.2, S).alert
    assert not P.decide_scam("none", 0.9, S).alert


def test_missed_dose_alerts():
    assert P.decide_missed_dose(S).alert


def test_bill_due_within_2_days_unpaid_alerts():
    assert P.decide_bill(2, paid=False, settings=S).alert
    assert P.decide_bill(0, paid=False, settings=S).alert


def test_bill_due_later_or_paid_does_not_alert():
    assert not P.decide_bill(5, paid=False, settings=S).alert
    assert not P.decide_bill(1, paid=True, settings=S).alert


def test_fake_news_off_by_default_on_when_opted_in():
    assert not P.decide_fake_news(S).alert
    assert P.decide_fake_news({**S, "fake_news": True}).alert


def test_family_can_turn_rules_off():
    off = P.settings_from_json(json.dumps({"scam_high": False, "missed_dose": False}))
    assert not P.decide_scam("high", 0.9, off).alert
    assert not P.decide_missed_dose(off).alert


def test_bad_or_unknown_settings_fall_back_to_defaults():
    assert P.settings_from_json("not json") == S
    assert P.settings_from_json('{"hack": 1}') == S


# --- linking ---
@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    linking._wrong_tries.clear()


def test_code_join_and_approval(db):
    code = linking.new_code(1, 10, "Ramesh")
    assert len(code) == 6 and code.isdigit()
    status, fam, link_id = linking.join(code, 2, 20, "Aditi", "Papa")
    assert status == "ok" and fam["elder_user_id"] == 1
    assert store.links_of_elder(1) == []                 # not before the elder approves
    store.set_link_status(link_id, "approved")
    assert [l["member_user_id"] for l in store.links_of_elder(1)] == [2]
    assert store.links_of_member(2)[0]["elder_label"] == "Papa"


def test_wrong_code_and_guessing_limit(db):
    linking.new_code(1, 10, "Ramesh")
    for _ in range(linking.MAX_WRONG_TRIES):
        assert linking.join("000000", 2, 20, "X", "")[0] == "bad_code"
    assert linking.join("000000", 2, 20, "X", "")[0] == "too_many_tries"


def test_cannot_join_own_code_or_twice(db):
    code = linking.new_code(1, 10, "Ramesh")
    assert linking.join(code, 1, 10, "Ramesh", "")[0] == "own_code"
    _, _, link_id = linking.join(code, 2, 20, "Aditi", "")
    store.set_link_status(link_id, "approved")
    assert linking.join(code, 2, 20, "Aditi", "")[0] == "already_linked"


def test_expired_code_rejected(db, monkeypatch):
    code = linking.new_code(1, 10, "Ramesh")
    monkeypatch.setattr(linking.time, "time", lambda: 9e12)  # far future
    assert linking.join(code, 2, 20, "Aditi", "")[0] == "bad_code"


# --- notifier: decisions are LOGGED, alerts go only to approved members ---
def _scam(risk, conf=0.9):
    return SimpleNamespace(risk=risk, confidence=conf, scam_type="kyc", signals=["urgency"])


def test_alert_sent_to_approved_members_and_logged(db):
    code = linking.new_code(1, 10, "Ramesh")
    _, _, approved = linking.join(code, 2, 20, "Aditi", "Papa")
    store.set_link_status(approved, "approved")
    linking.join(code, 3, 30, "Stranger", "")            # still pending -> no alerts
    bot = MagicMock(); bot.send_message = AsyncMock()
    sent = asyncio.run(notifier.scam_checked(bot, 1, _scam("high")))
    assert sent == 1 and bot.send_message.call_args.args[0] == 20
    assert "Papa" in bot.send_message.call_args.args[1]
    row = store.connect().execute("SELECT decision, reason, sent_to FROM alerts").fetchone()
    assert tuple(row) == ("alert", "high risk scam", 1)


def test_no_alert_is_also_logged(db):
    bot = MagicMock(); bot.send_message = AsyncMock()
    asyncio.run(notifier.scam_checked(bot, 1, _scam("low")))
    asyncio.run(notifier.scam_checked(bot, 1, _scam("high")))   # no family linked
    rows = store.connect().execute("SELECT decision, reason FROM alerts").fetchall()
    assert [r[0] for r in rows] == ["no_alert", "no_alert"]
    assert "no family member is linked" in rows[1][1]
    bot.send_message.assert_not_called()


def test_alert_text_uses_they_not_gender(db):
    from src.bot import messages_hi_en as M
    text = M.family_scam_alert("Papa", "high", "kyc")
    assert "They were told" in text and " he " not in text.lower() and " she " not in text.lower()

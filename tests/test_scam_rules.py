"""Tests for the RULE part of the scam helper (src/helpers/scam.py).

Tests detect_signals() and rule_risk() only — no Claude calls.
"""
from src.helpers.scam import detect_signals, rule_risk, _domain_is_suspicious


def _codes(text, flags=None):
    return {c for c, _ in detect_signals(text, flags or {})}


# --- individual signals ---
def test_urgency_signal():
    assert "urgency" in _codes("Act immediately or lose access")


def test_threat_signal():
    assert "threat" in _codes("Your account will be blocked and police will arrest you")


def test_otp_signal_from_text_or_flag():
    assert "otp_request" in _codes("Share the OTP you received")
    assert "otp_request" in _codes("share the code", {"otp": True})


def test_prize_signal():
    assert "prize" in _codes("Congratulations, you won the KBC lottery prize")


def test_remote_app_signal():
    assert "remote_app" in _codes("Install AnyDesk to continue")


def test_personal_upi_signal():
    assert "personal_upi" in _codes("Send the money to [UPI:personal] now")


def test_money_request_signal():
    assert "money_request" in _codes("Pay a processing fee of Rs 2000 to claim")


# --- suspicious domains (defanged, never fetched) ---
def test_suspicious_tld():
    bad, _ = _domain_is_suspicious("sbi-kyc-update[.]xyz")
    assert bad is True


def test_bank_lookalike_domain():
    bad, _ = _domain_is_suspicious("hdfc-secure-login[.]com")
    assert bad is True


def test_normal_domain_not_flagged():
    bad, _ = _domain_is_suspicious("indianexpress[.]com")
    assert bad is False


# --- rule_risk scoring ---
def test_remote_app_is_high():
    sig = detect_signals("Please install TeamViewer now")
    assert rule_risk(sig) == "high"


def test_otp_request_is_high():
    sig = detect_signals("Tell me the OTP sent to your phone")
    assert rule_risk(sig) == "high"


def test_suspicious_domain_plus_urgency_is_high():
    sig = detect_signals("URGENT: verify at sbi-login[.]xyz immediately")
    assert rule_risk(sig) == "high"


def test_two_signals_is_medium():
    # prize + money_request, no single-strong signal
    sig = detect_signals("You won a prize! Pay a registration fee to claim")
    assert rule_risk(sig) == "medium"


def test_no_signals_is_none():
    sig = detect_signals("Happy birthday, see you at dinner tonight")
    assert rule_risk(sig) == "none"


# --- genuine messages must not trigger urgency (false-alarm guard) ---
def test_plain_today_is_not_urgency():
    assert "urgency" not in _codes("Your order will be delivered today between 2 and 5 PM")


def test_deadline_today_is_urgency():
    assert "urgency" in _codes("Update your details by today or face problems")


def test_genuine_bank_alert_is_none():
    sig = detect_signals("Rs 2,000 debited from your account via UPI. Balance Rs 15,340.")
    assert rule_risk(sig) == "none"


# --- urgent-but-genuine family messages (false-alarm guards) ---
def test_urgency_alone_is_at_most_low():
    assert rule_risk(detect_signals("Mummy, come home right now, guests have arrived!")) == "low"


def test_school_closed_is_not_a_threat():
    assert "threat" not in _codes("Urgent: school will remain closed today due to rain")


def test_im_fine_is_not_a_threat():
    assert "threat" not in _codes("Don't worry, I am fine")


def test_account_closed_is_a_threat():
    assert "threat" in _codes("Your account will be closed today")


# --- backup model guard rails ---
def test_backup_cannot_lower_risk_and_codes_are_replaced(monkeypatch):
    import time
    from src.core import llm
    from src.helpers import scam
    monkeypatch.setattr(llm, "_claude_paused_until", time.time() + 600)
    monkeypatch.setattr(scam.llm, "ask_claude", lambda *a, **k: {
        "risk": "none", "reasons_simple": ["threat", "urgency"], "what_to_do": []})
    r = scam.analyze("URGENT: your account will be blocked, share OTP now")
    assert r.risk == "high"                                   # rules said high
    assert all(len(x.split()) >= 3 for x in r.reasons)        # plain sentences, not codes

"""Tests for the RULE layer of the router (src/router/router.py).

These test route_by_rules() only — the fast, free, predictable part.
They must NOT call Claude (route_by_rules never does).
"""
from src.router.router import route_by_rules
from src.understand.message import Message


def _msg(text, input_type="text", flags=None):
    return Message(text=text, input_type=input_type, language="en",
                   redaction_flags=flags or {})


# --- Bill ---
def test_bill_with_amount_and_date():
    r = route_by_rules(_msg("Electricity bill amount Rs 1850 due 05/11/2026"))
    assert r is not None and r.type == "bill_or_letter"
    assert r.source == "rule"


def test_bill_with_amount_no_date_is_lower_confidence():
    r = route_by_rules(_msg("Your mobile bill amount Rs 399 is generated"))
    assert r is not None and r.type == "bill_or_letter"
    assert r.confidence < 0.85


# --- Medicine ---
def test_medicine_photo_with_dosage():
    r = route_by_rules(_msg("AMLONG Amlodipine Tablets IP 5mg", input_type="image"))
    assert r is not None and r.type == "medicine"


def test_medicine_text_dosage_plus_word():
    r = route_by_rules(_msg("Take one Metformin tablet 500 mg"))
    assert r is not None and r.type == "medicine"


# --- Scam ---
def test_scam_kyc_plus_link_flag():
    r = route_by_rules(_msg("Your KYC is blocked, verify now", flags={"link": True}))
    assert r is not None and r.type == "scam"


def test_scam_two_signal_groups():
    r = route_by_rules(_msg("URGENT: account suspended, click link to reactivate"))
    assert r is not None and r.type == "scam"


def test_scam_remote_access_app_single_strong_signal():
    r = route_by_rules(_msg("Please install AnyDesk so we can help you"))
    assert r is not None and r.type == "scam"


def test_scam_prize_and_fee():
    r = route_by_rules(_msg("You won a lottery prize! Pay processing fee to claim"))
    assert r is not None and r.type == "scam"


# --- Ambiguous cases must be left to the LLM (return None) ---
def test_plain_greeting_defers_to_llm():
    assert route_by_rules(_msg("Happy Diwali to the whole family")) is None


def test_bank_debit_alert_is_not_rule_scam():
    # A genuine debit alert has no 2+ scam groups and no bill keyword+amount+date.
    assert route_by_rules(_msg("Rs 2000 debited from your account via UPI")) is None


def test_single_kyc_word_defers_to_llm():
    # One weak signal only -> let Claude judge (could be a real bank reminder).
    assert route_by_rules(_msg("Please complete your KYC at the branch")) is None


# --- everyday urgency words alone must not route to scam ---
def test_urgent_family_message_defers_to_llm():
    assert route_by_rules(_msg("Please confirm today if you are coming for dinner")) is None


def test_school_closed_defers_to_llm():
    assert route_by_rules(_msg("Urgent: school will remain closed today due to rain")) is None

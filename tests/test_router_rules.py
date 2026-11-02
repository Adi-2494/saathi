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


# --- chat: the user talking to the bot ---
def test_thanks_and_greetings_are_chat():
    for text in ("Thanks", "thank you so much ji", "ok", "धन्यवाद", "theek hai beta", "Namaste"):
        r = route_by_rules(_msg(text))
        assert r is not None and r.type == "chat", text


def test_questions_are_left_to_claude_not_forced_to_chat():
    # Could be a follow-up OR a description of a received message: Claude decides.
    assert route_by_rules(_msg("why is this a scam?")) is None


def test_forwarded_message_is_never_chat(monkeypatch):
    from src.router import router as R
    msg = _msg("Thanks")
    msg.is_forwarded = True
    assert route_by_rules(msg) is None
    monkeypatch.setattr(R.llm, "ask_claude", lambda *a, **k: {"type": "chat", "confidence": 0.9})
    assert R.route(msg).type == "normal"


def test_scam_words_win_over_chat_words():
    r = route_by_rules(_msg("Thanks! Share the OTP to claim your lottery prize"))
    assert r is not None and r.type == "scam"


# --- photos ---
def test_receipt_photo_is_bill_by_rule():
    r = route_by_rules(_msg("Retail Invoice Sub Total : 464.00 Grand Total : 487.00", input_type="image"))
    assert r is not None and r.type == "bill_or_letter"


def test_photo_is_never_chat(monkeypatch):
    from src.router import router as R
    monkeypatch.setattr(R.llm, "ask_claude", lambda *a, **k: {"type": "chat", "confidence": 0.9})
    assert R.route(_msg("Thankyou", input_type="image")).type != "chat"
    assert route_by_rules(_msg("Thankyou", input_type="image")) is None


def test_total_in_typed_scam_is_not_a_bill():
    r = route_by_rules(_msg("You won a total of Rs 25,00,000 in KBC lottery, pay processing fee"))
    assert r is not None and r.type == "scam"


def test_simple_chat_kinds():
    from src.router.router import simple_chat_kind
    assert simple_chat_kind("hi") == "greeting"
    assert simple_chat_kind("thank you ji") == "thanks"
    assert simple_chat_kind("धन्यवाद") == "thanks"
    assert simple_chat_kind("ok") == "ack"
    assert simple_chat_kind("good night") == "bye"


# --- ice-cream receipt vs medicine strip (real bug: "150 ML scoop" -> medicine) ---
ICE_CREAM = ("Havmor ICE CREAM TAX INVOICE BILL NO: INV-1056 MOCHA BROWNIE FUDGE 150 ML SCOOP "
             "1 105.71 105.71 WAFFLE CONE 14.29 SUB TOTAL 120.00 GRAND TOTAL 126.00")


def test_ice_cream_receipt_photo_is_bill_not_medicine():
    r = route_by_rules(_msg(ICE_CREAM, input_type="image"))
    assert r is not None and r.type == "bill_or_letter"


def test_ml_alone_is_not_medicine():
    assert route_by_rules(_msg("Mango juice 200 ml pack", input_type="image")) is None


def test_medicine_strip_photo_still_medicine():
    r = route_by_rules(_msg("Amlodipine Tablets IP 5 mg Each tablet contains", input_type="image"))
    assert r is not None and r.type == "medicine"


# --- corrections about the previous item ---
def test_correction_marks_about_previous(monkeypatch):
    from src.router import router as R
    monkeypatch.setattr(R.llm, "ask_claude", lambda *a, **k: {
        "type": "bill_or_letter", "confidence": 0.9, "about_previous": True})
    r = R.route(_msg("It's the icecream bill"), previous_item=ICE_CREAM)
    assert r.type == "bill_or_letter" and r.about_previous


def test_no_previous_item_means_not_about_previous(monkeypatch):
    from src.router import router as R
    monkeypatch.setattr(R.llm, "ask_claude", lambda *a, **k: {
        "type": "bill_or_letter", "confidence": 0.9, "about_previous": True})
    assert not R.route(_msg("It's the icecream bill")).about_previous


def test_photo_is_never_about_previous(monkeypatch):
    from src.router import router as R
    seen = {}
    def fake(prompt, **k):
        seen["prompt"] = prompt
        return {"type": "normal", "confidence": 0.9, "about_previous": True}
    monkeypatch.setattr(R.llm, "ask_claude", fake)
    r = R.route(_msg("some blurry words", input_type="image"), previous_item=ICE_CREAM)
    assert not r.about_previous and "previous item" not in seen["prompt"]


# --- rules that also protect the small backup model ---
def test_kbc_lakh_lottery_is_scam_by_rule():
    r = route_by_rules(_msg("Mujhe message aaya hai ki maine KBC lottery mein 25 lakh jeete hain, kya yeh sach hai?"))
    assert r is not None and r.type == "scam"


def test_followup_question_is_chat():
    from src.router.router import route
    r = route(_msg("why is it a scam?"), context="Checked a message for scams: high risk")
    assert r.type == "chat" and r.source == "rule-followup"


def test_question_without_context_is_not_forced_chat(monkeypatch):
    from src.router import router as R
    monkeypatch.setattr(R.llm, "ask_claude", lambda *a, **k: {"type": "scam", "confidence": 0.9})
    assert R.route(_msg("why is your account blocked?")).type == "scam"


def test_question_with_link_is_not_followup():
    from src.router.router import is_followup
    m = _msg("why is this link sbi-kyc[.]xyz asking for KYC?", flags={"link": True})
    assert not is_followup(m, "some context")

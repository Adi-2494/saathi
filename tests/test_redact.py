"""Tests for src/core/redact.py — the privacy redaction (Section 5.8).

These are RULE tests: they must NOT call Claude. Pure, fast, deterministic.
"""
from src.core.redact import redact, redact_text


def test_phone_number_indian_mobile():
    out, flags = redact("Call me on 9876543210 today")
    assert "[PHONE]" in out
    assert "9876543210" not in out
    assert flags.get("phone") is True


def test_phone_with_country_code_and_spaces():
    assert "[PHONE]" in redact_text("Ring +91 98765 43210 now")
    assert "98765" not in redact_text("Ring +91 98765 43210 now")


def test_pan_number():
    out, flags = redact("My PAN is ABCDE1234F for the form")
    assert "[PAN]" in out and "ABCDE1234F" not in out
    assert flags.get("pan") is True


def test_aadhaar_number_grouped():
    out, flags = redact("Aadhaar 1234 5678 9012 verification")
    assert "[AADHAAR]" in out and "1234 5678 9012" not in out
    assert flags.get("aadhaar") is True


def test_card_number():
    out, flags = redact("Card 4111 1111 1111 1111 blocked")
    assert "[CARD]" in out and "4111" not in out
    assert flags.get("card") is True


def test_otp_in_context():
    out, flags = redact("Your OTP is 445566 do not share")
    assert "[OTP]" in out and "445566" not in out
    assert flags.get("otp") is True


def test_link_is_defanged_to_domain_only():
    out, flags = redact("Update KYC at https://sbi-kyc-update.xyz/login now")
    assert "sbi-kyc-update[.]xyz" in out
    assert "https://" not in out
    assert "/login" not in out
    assert flags.get("link") is True


def test_upi_personal_vs_merchant():
    personal = redact_text("Send money to ramesh123@okaxis please")
    assert "[UPI:personal]" in personal and "ramesh123" not in personal

    merchant = redact_text("Pay at bigstore.pay@ybl")
    assert "[UPI:merchant]" in merchant


def test_account_number():
    # Use a 14-digit number: a 12-digit one is indistinguishable from Aadhaar
    # (same length) and is deliberately redacted as [AADHAAR] instead — either
    # way the number is hidden, which is what privacy requires.
    out, flags = redact("Credited to account 50100123456789 yesterday")
    assert "[ACCOUNT]" in out
    assert flags.get("account") is True


def test_twelve_digit_number_is_still_redacted():
    # A 12-digit account collides with Aadhaar length; it must still be hidden.
    out, _ = redact("Credited to account 123456789012 yesterday")
    assert "123456789012" not in out


def test_currency_amount_is_kept():
    # The bill helper needs amounts, so they must survive redaction.
    out, _ = redact("Electricity bill of Rs 1850 due on 5 Nov")
    assert "1850" in out


def test_empty_input_is_safe():
    assert redact("") == ("", {})
    assert redact_text("") == ""


def test_plain_message_unchanged():
    text = "Happy Diwali to the whole family"
    out, flags = redact(text)
    assert out == text
    assert flags == {}


# --- AI-written replies: no phone numbers / websites from the model's memory ---
from src.core.redact import remove_unverified_contacts


def test_ai_phone_number_replaced():
    out = remove_unverified_contacts("Please call SBI customer care at 1800-11-55223.")
    assert "1800" not in out and "bank card" in out


def test_helpline_1930_and_portal_kept():
    text = "Call 1930 or report at cybercrime.gov.in right now."
    assert remove_unverified_contacts(text) == text


def test_ai_website_replaced():
    assert "sbi.co.in" not in remove_unverified_contacts("Visit www.onlinesbi.sbi.co.in to check.")


def test_amounts_and_times_kept():
    text = "Pay ₹1,850 by 5 Nov at 10:00 AM."
    assert remove_unverified_contacts(text) == text

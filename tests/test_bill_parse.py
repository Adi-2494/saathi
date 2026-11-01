"""Tests for the RULE part of the bill helper (src/helpers/bill.py).

Claude is mocked — tests never call it.
"""
from datetime import date

from src.helpers import bill
from src.helpers.bill import find_amount_due, find_amounts, find_dates, find_due_date


# --- amounts ---
def test_rupee_symbol_and_rs_formats():
    assert find_amounts("₹1,850 and Rs. 2,340.50 and INR 99") == [1850.0, 2340.5, 99.0]


def test_indian_grouping_lakh():
    assert find_amounts("Total Rs 1,23,456") == [123456.0]


def test_slash_dash_amount():
    assert find_amounts("Fee 1850/- only") == [1850.0]


def test_labelled_amount_wins_over_other_amounts():
    text = "Previous balance Rs 500. Amount Payable: Rs. 1,850.00 Due Date 05/11/2026"
    assert find_amount_due(text) == 1850.0


def test_credit_card_total_due_not_minimum():
    text = "Minimum Amount Due ₹ 623.00  Total Amount Due ₹12,456.78"
    assert find_amount_due(text) == 12456.78


def test_hindi_amount_label():
    assert find_amount_due("बिजली बिल देय राशि ₹ 2,340 अंतिम तिथि 12-11-2026") == 2340.0


def test_ambiguous_amounts_return_none():
    # Two unlabelled amounts: rules don't guess, Claude decides.
    assert find_amount_due("Rs 500 and Rs 700") is None


# --- dates ---
def test_indian_numeric_date_is_day_first():
    assert [d for _, d in find_dates("Due Date: 05/11/2026")] == [date(2026, 11, 5)]


def test_short_year_and_dashes():
    assert [d for _, d in find_dates("due 05-11-26")] == [date(2026, 11, 5)]


def test_month_name_formats():
    dates = [d for _, d in find_dates("5 Nov 2026, 05-Nov-2026 and November 5, 2026")]
    assert dates == [date(2026, 11, 5)] * 3


def test_impossible_date_is_ignored():
    assert find_dates("31/02/2026") == []


def test_due_date_found_by_label():
    assert find_due_date("Bill Date 20/10/2026 Due Date 05/11/2026") == date(2026, 11, 5)


def test_bill_date_after_amount_due_is_not_due_date():
    # "due" appears before the BILL date, but the closest label is "Bill date".
    text = "Amount due Rs 500 Bill date 20/10/2026 Pay by 05/11/2026"
    assert find_due_date(text) == date(2026, 11, 5)


def test_hindi_due_label():
    assert find_due_date("अंतिम तिथि 12-11-2026") == date(2026, 11, 12)


# --- Claude combine + validation (Claude mocked) ---
TEXT = "Electricity Bill. Bill Amount: Rs. 1,850.00 Due Date: 05/11/2026"


def test_claude_values_accepted_when_in_text(monkeypatch):
    monkeypatch.setattr(bill.llm, "ask_claude", lambda *a, **k: {
        "doc_type": "electricity", "amount": 1850, "due_date": "2026-11-05",
        "action_needed": "Pay before 5 Nov.", "confidence": 0.9})
    r = bill.analyze(TEXT)
    assert (r.doc_type, r.amount, r.due_date) == ("electricity", 1850.0, date(2026, 11, 5))


def test_invented_claude_numbers_are_rejected(monkeypatch):
    # Claude "hallucinates" an amount and date that are not in the text.
    monkeypatch.setattr(bill.llm, "ask_claude", lambda *a, **k: {
        "doc_type": "electricity", "amount": 9999, "due_date": "2026-12-25",
        "action_needed": "", "confidence": 0.9})
    r = bill.analyze(TEXT)
    assert r.amount == 1850.0 and r.due_date == date(2026, 11, 5)


def test_claude_unavailable_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(bill.llm, "ask_claude", lambda *a, **k: None)
    r = bill.analyze(TEXT)
    assert r.amount == 1850.0 and r.due_date == date(2026, 11, 5) and not r.llm_used


def test_unknown_doc_type_becomes_other(monkeypatch):
    monkeypatch.setattr(bill.llm, "ask_claude", lambda *a, **k: {"doc_type": "pizza"})
    assert bill.analyze(TEXT).doc_type == "other"


# --- receipts (already paid) ---
def test_receipt_reply_says_nothing_to_do():
    from src.bot import messages_hi_en as M
    r = bill.BillResult("receipt", 484.0, None, "", 0.9)
    text = M.bill_reply(r, [], date(2026, 11, 1))
    assert "receipt" in text and "₹484" in text and "remind" not in text.lower()
    assert "Electricity" not in text


def test_sub_total_is_read_on_receipts():
    assert find_amount_due("Total Qty : 2.0  Sub Total : 484.00") == 484.0


def test_no_due_date_reply_has_no_confusing_example():
    from src.bot import messages_hi_en as M
    r = bill.BillResult("water", 300.0, None, "", 0.9)
    assert "Electricity" not in M.bill_reply(r, [], date(2026, 11, 1))

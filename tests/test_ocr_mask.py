"""Tests for personal-data masking in photos (src/understand/ocr.py). No Tesseract, no Claude."""
from src.understand.ocr import personal_word_indexes


def _data(lines):
    """Fake Tesseract word data: one list of words per line."""
    d = {k: [] for k in ("text", "block_num", "par_num", "line_num", "left", "top", "width", "height")}
    for ln, words in enumerate(lines):
        for w in words:
            d["text"].append(w); d["block_num"].append(1); d["par_num"].append(1)
            d["line_num"].append(ln)
            for k in ("left", "top", "width", "height"):
                d[k].append(0)
    return d


def _hidden(lines):
    d = _data(lines)
    return [d["text"][i] for i in personal_word_indexes(d)]


def test_phone_and_account_numbers_hidden():
    assert _hidden([["Phone", "9876543210"], ["A/c", "No", "123456789012"]]) == ["9876543210", "123456789012"]


def test_aadhaar_and_card_groups_hidden():
    assert _hidden([["Aadhaar", "1234", "5678", "9012"]]) == ["1234", "5678", "9012"]


def test_name_and_address_after_label_hidden():
    assert _hidden([["Name:", "Ramesh", "Kumar"], ["Address:", "12", "MG", "Road"]]) == \
        ["Ramesh", "Kumar", "12", "MG", "Road"]


def test_email_upi_pan_hidden():
    assert _hidden([["ravi@okaxis", "ABCDE1234F"]]) == ["ravi@okaxis", "ABCDE1234F"]


def test_amounts_and_dates_are_kept():
    assert _hidden([["Grand", "Total", ":", "1,23,456.00"], ["Due", "Date", "05/11/2026"],
                    ["Sub", "Total", "487.00"]]) == []


def test_patient_name_on_prescription_hidden():
    assert _hidden([["Patient:", "Ramesh", "Kumar"], ["Rx"], ["Tab", "Dolo", "650", "1-0-1"]]) == \
        ["Ramesh", "Kumar"]

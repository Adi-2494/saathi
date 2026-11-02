"""Tests for the prescription reader (src/helpers/prescription.py). Claude is mocked."""
from datetime import date

from src.helpers import prescription as RX
from src.helpers.prescription import slots_to_times
from src.understand.message import Message
from src.router.router import route_by_rules


# --- doctor's notation -> clock times (code, not Claude) ---
def test_pattern_1_0_1_is_morning_and_night():
    assert slots_to_times("1-0-1", "") == (["08:00", "21:00"], False)


def test_pattern_with_spaces_and_half():
    assert slots_to_times("½ - 0 - 1", "") == (["08:00", "21:00"], False)


def test_four_slot_pattern():
    assert slots_to_times("1-1-1-1", "") == (["08:00", "14:00", "18:00", "21:00"], False)


def test_frequency_codes():
    assert slots_to_times("", "OD") == (["08:00"], False)
    assert slots_to_times("", "BD") == (["08:00", "21:00"], False)
    assert slots_to_times("", "TDS") == (["08:00", "14:00", "21:00"], False)
    assert slots_to_times("", "HS") == (["22:00"], False)


def test_sos_means_no_reminder():
    assert slots_to_times("", "SOS") == ([], True)


def test_pattern_wins_over_frequency():
    assert slots_to_times("1-0-0", "BD") == (["08:00"], False)


def test_unknown_notation_gives_no_times():
    assert slots_to_times("", "") == ([], False)


# --- reading: only medicines really on the prescription survive ---
TEXT = ("Dr. A. Sharma MBBS Reg No [NUMBER]\nRx\n1. Tab Dolo 650 1-0-1 after food x 5 days\n"
        "2. Tab Pantop 40 1-0-0 before food\n3. Tab Cetirizine 10 SOS")


def test_read_prescription(monkeypatch):
    monkeypatch.setattr(RX.llm, "ask_claude", lambda *a, **k: {"medicines": [
        {"name": "Dolo 650", "pattern": "1-0-1", "frequency": "", "note": "after food", "duration_days": 5},
        {"name": "Pantop 40", "pattern": "1-0-0", "frequency": "", "note": "before food", "duration_days": None},
        {"name": "Cetirizine 10", "pattern": "", "frequency": "SOS", "note": "", "duration_days": None},
        {"name": "Azithromycin 500", "pattern": "1-0-0", "frequency": "", "note": "", "duration_days": 3},
    ]})
    r = RX.read(TEXT, today=date(2026, 11, 2))
    names = [m.name for m in r.medicines]
    assert names == ["Dolo 650", "Pantop 40", "Cetirizine 10"]   # invented Azithromycin dropped
    dolo, pantop, cetirizine = r.medicines
    assert dolo.times == ["08:00", "21:00"] and dolo.end_date == "2026-11-06"  # 2..6 Nov = 5 days
    assert pantop.times == ["08:00"] and pantop.end_date is None
    assert cetirizine.as_needed and cetirizine.times == []


def test_claude_unavailable(monkeypatch):
    monkeypatch.setattr(RX.llm, "ask_claude", lambda *a, **k: None)
    assert RX.read(TEXT).medicines == []


# --- router ---
def _img(text):
    return Message(text=text, input_type="image", language="en")


def test_prescription_photo_routed_by_rule():
    r = route_by_rules(_img(TEXT))
    assert r is not None and r.type == "prescription"


def test_medicine_strip_is_not_prescription():
    r = route_by_rules(_img("Amlodipine Tablets IP 5 mg Each tablet contains Amlodipine"))
    assert r is not None and r.type == "medicine"


def test_pharmacy_bill_is_still_a_bill():
    r = route_by_rules(_img("Apollo Pharmacy Invoice Dolo 650 Tab 1 30.00 Grand Total 30.00"))
    assert r is not None and r.type == "bill_or_letter"


# --- reading the PHOTO (sonnet), guesses stripped ---
def test_read_image_strips_guesses_keeps_strength(monkeypatch):
    monkeypatch.setattr(RX.llm, "ask_claude_image", lambda *a, **k: (
        '{"medicines": [{"name": "Tab Metrogyl (400)", "frequency": "BD", "unclear": false},'
        ' {"name": "Rifaxyl 400 (probably Rifaximin 400)", "frequency": "OD", "unclear": true}]}'))
    r = RX.read_image(b"jpeg", today=date(2026, 11, 2))
    assert [m.name for m in r.medicines] == ["Tab Metrogyl (400)", "Rifaxyl 400"]
    assert r.medicines[1].unclear and not r.medicines[0].unclear


# --- corrections before saving ---
def _list():
    return [RX.RxMedicine("Metrogyl 400", ["08:00", "21:00"]),
            RX.RxMedicine("Rifaxyl 400", ["08:00"], unclear=True),
            RX.RxMedicine("Enterogermina", ["08:00", "21:00"], unclear=True)]


def _edit(monkeypatch, reply):
    monkeypatch.setattr(RX.llm, "ask_claude", lambda *a, **k: reply)


def test_update_by_notation(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "edit", "edits": [{"action": "update", "index": 3, "frequency": "TDS"}]})
    e = RX.apply_edit(meds, "the last medicine is 3 times a day")
    assert e.kind == "applied" and meds[2].times == ["08:00", "14:00", "21:00"] and not meds[2].unclear


def test_update_by_clock_times(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "edit", "edits": [{"action": "update", "index": 1, "times": "7 am 7 pm"}]})
    RX.apply_edit(meds, "Metrogyl at 7 in the morning and 7 at night")
    assert meds[0].times == ["07:00", "19:00"]


def test_remove_and_add(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "edit", "edits": [
        {"action": "remove", "index": 2},
        {"action": "add", "name": "Dolo 650", "pattern": "0-0-1", "duration_days": 3}]})
    e = RX.apply_edit(meds, "remove the second one and add Dolo 650 at night for 3 days",
                      today=date(2026, 11, 2))
    assert [m.name for m in meds] == ["Metrogyl 400", "Enterogermina", "Dolo 650"]
    assert meds[2].times == ["21:00"] and meds[2].end_date == "2026-11-04"
    assert len(e.changes) == 2


def test_medical_advice_is_refused(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "refused", "reply": "Please ask your doctor about that."})
    e = RX.apply_edit(meds, "should I take 2 tablets of Metrogyl?")
    assert e.kind == "refused" and meds == _list()


def test_not_an_edit_passes_through(monkeypatch):
    _edit(monkeypatch, {"kind": "not_an_edit"})
    assert RX.apply_edit(_list(), "hi").kind == "not_an_edit"


def test_out_of_range_index_is_ignored(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "edit", "edits": [{"action": "update", "index": 9, "frequency": "OD"}]})
    assert RX.apply_edit(meds, "number 9 once a day").kind == "invalid" and meds == _list()


def test_confirm_clears_unclear_flag(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "edit", "edits": [{"action": "confirm", "index": "3"}]})
    e = RX.apply_edit(meds, "yes the last one is right")
    assert e.kind == "applied" and not meds[2].unclear and meds[2].times == ["08:00", "21:00"]


def test_note_kept_on_update(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "edit", "edits": [
        {"action": "update", "index": 1, "frequency": "OD", "note": "before breakfast"}]})
    RX.apply_edit(meds, "Metrogyl once a day before breakfast")
    assert meds[0].times == ["08:00"] and meds[0].note == "before breakfast"


def test_part_of_day_wins_over_frequency(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "edit", "edits": [
        {"action": "update", "index": 2, "frequency": "OD", "slots": ["afternoon"], "note": "after lunch"}]})
    RX.apply_edit(meds, "Rifaxyl is once a day after lunch")
    assert meds[1].times == ["14:00"]


def test_clock_time_wins_over_everything(monkeypatch):
    meds = _list()
    _edit(monkeypatch, {"kind": "edit", "edits": [
        {"action": "update", "index": 2, "frequency": "OD", "slots": ["afternoon"], "times": "1:30 pm"}]})
    RX.apply_edit(meds, "Rifaxyl once at 1:30 pm after lunch")
    assert meds[1].times == ["13:30"]


# --- real bug: a prescription with only "1 BD" lines was read as ONE medicine strip ---
REAL = "16/8/26\n\nTab Metrogyl (400) - 1 BD\nTab Rifaxy (200) - 1 BD\nCap Rabem DSR - 1 BD\nEnterogermina - 1 TDS"


def test_bd_only_prescription_photo_is_prescription():
    r = route_by_rules(_img(REAL))
    assert r is not None and r.type == "prescription"


def test_llm_saying_medicine_is_corrected_for_multi_medicine_text():
    from src.router.router import looks_like_prescription
    assert looks_like_prescription(REAL)
    assert not looks_like_prescription("Amlodipine Tablets IP 5 mg Each tablet contains Amlodipine")
    assert not looks_like_prescription("DOLO-650 Paracetamol Tablets IP 650 mg")

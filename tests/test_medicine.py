"""Tests for the medicine helper + dose scheduling (Phase 6). Claude is mocked."""
import time
from datetime import date, datetime

from src.bot import messages_hi_en as M
from src.core import config, store
from src.helpers import medicine
from src.helpers.medicine import MedResult, match_schedule, parse_addmed
from src.scheduler import medicine_reminders as MR
from src.scheduler.reminders import TZ


# --- /addmed parsing ---
def test_addmed_name_and_times():
    assert parse_addmed("Amlodipine 5mg 08:00 20:00") == ("Amlodipine 5mg", ["08:00", "20:00"])


def test_addmed_am_pm_times():
    assert parse_addmed("Metformin 500 mg 8am 8:30 pm") == ("Metformin 500 mg", ["08:00", "20:30"])


def test_addmed_dose_number_is_not_a_time():
    assert parse_addmed("Dolo 650") == ("Dolo 650", [])


def test_addmed_invalid_time_ignored():
    assert parse_addmed("Vitamin D 25:00 09:00")[1] == ["09:00"]


# --- label reading: only what's ON the label survives ---
LABEL = "AMLONG 5 Amlodipine Tablets IP 5 mg Each tablet contains Amlodipine Besilate IP eq. to Amlodipine 5 mg"


def test_label_values_kept_when_on_label(monkeypatch):
    monkeypatch.setattr(medicine.llm, "ask_claude", lambda *a, **k: {
        "brand_name": "Amlong", "generic_name": "Amlodipine", "strength": "5 mg",
        "purpose_on_label": "", "confidence": 0.9})
    r = medicine.read_label(LABEL)
    assert (r.brand_name, r.generic_name, r.strength) == ("Amlong", "Amlodipine", "5 mg")


def test_invented_purpose_is_dropped(monkeypatch):
    # Claude "knows" amlodipine is for blood pressure — but the label doesn't say so.
    monkeypatch.setattr(medicine.llm, "ask_claude", lambda *a, **k: {
        "brand_name": "Amlong", "generic_name": "Amlodipine", "strength": "5 mg",
        "purpose_on_label": "for high blood pressure", "confidence": 0.9})
    assert medicine.read_label(LABEL).purpose_on_label == ""


def test_invented_name_is_dropped(monkeypatch):
    monkeypatch.setattr(medicine.llm, "ask_claude", lambda *a, **k: {
        "brand_name": "Crocin", "generic_name": "Paracetamol", "strength": "500 mg"})
    r = medicine.read_label(LABEL)
    assert r.brand_name == "" and r.generic_name == "" and r.strength == "5 mg"  # rule strength


# --- matching to the saved list ---
def _row(name, times="08:00"):
    return {"id": 1, "name": name, "times": times}


def test_matches_by_generic_name():
    r = MedResult("Amlong", "Amlodipine", "5 mg", "", 0.9)
    match, differs = match_schedule(r, [_row("Metformin 500mg"), _row("Amlodipine 5mg")])
    assert match["name"] == "Amlodipine 5mg" and not differs


def test_strength_mismatch_flagged():
    r = MedResult("Amlong", "Amlodipine", "10 mg", "", 0.9)
    match, differs = match_schedule(r, [_row("Amlodipine 5mg")])
    assert match is not None and differs


def test_not_in_list():
    r = MedResult("Dolo", "Paracetamol", "650 mg", "", 0.9)
    assert match_schedule(r, [_row("Amlodipine 5mg")]) == (None, False)


def test_reply_never_without_doctor_line():
    r = MedResult("Dolo", "Paracetamol", "650 mg", "", 0.9)
    assert "ask your doctor" in M.med_reply(r, None, False)
    assert "isn't in your list" in M.med_reply(r, None, False)


# --- dose scheduling ---
def test_dose_times_for_a_day():
    assert MR.dose_times("08:00,20:30", date(2026, 11, 2)) == [
        datetime(2026, 11, 2, 8, 0, tzinfo=TZ), datetime(2026, 11, 2, 20, 30, tzinfo=TZ)]


def test_dose_lifecycle_sent_then_missed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    med = store.add_medicine(1, 100, "Amlodipine 5mg", ["08:00"])
    now = time.time()
    store.ensure_dose(med, 1, 100, now - 10, miss_after=60)
    store.ensure_dose(med, 1, 100, now - 10, miss_after=60)  # no duplicate
    due = store.doses_to_send(now)
    assert len(due) == 1
    store.set_dose(due[0]["id"], sent=True)
    assert store.doses_to_send(now) == []
    assert store.doses_overdue(now) == []            # still inside the window
    assert len(store.doses_overdue(now + 120)) == 1  # window passed -> overdue


def test_medicine_added_late_has_no_missed_morning_dose(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    store.add_medicine(1, 100, "Amlodipine 5mg", ["00:00"])  # midnight already passed today
    MR.ensure_today_doses(datetime.now(TZ))
    assert store.dose_counts(1, 0) == {}


def test_deactivated_medicine_not_listed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    med = store.add_medicine(1, 100, "Amlodipine 5mg", ["08:00"])
    assert store.deactivate_medicine(med, user_id=2) is False  # not the owner
    assert store.deactivate_medicine(med, user_id=1) is True
    assert store.list_medicines(1) == []


# --- spoken-style times (guided /addmed) ---
def test_hinglish_times():
    assert parse_addmed("subah 8 aur raat 9")[1] == ["08:00", "21:00"]


def test_hindi_times():
    assert parse_addmed("सुबह 8 बजे और शाम 7 बजे")[1] == ["08:00", "19:00"]


def test_noon_and_midnight():
    assert parse_addmed("dopahar 12 raat 12")[1] == ["00:00", "12:00"]


def test_name_with_spoken_times():
    assert parse_addmed("Dolo 650 subah 9 raat 9") == ("Dolo 650", ["09:00", "21:00"])


def test_times_shown_with_am_pm():
    assert "8:00 AM" in M.med_added("Dolo 650", ["08:00", "21:00"])
    assert "9:00 PM" in M.med_added("Dolo 650", ["08:00", "21:00"])

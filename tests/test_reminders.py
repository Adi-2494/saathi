"""Tests for reminder planning + storage (src/scheduler/reminders.py). No Telegram, no Claude."""
from datetime import date, datetime

from src.bot import messages_hi_en as M
from src.core import config, store
from src.scheduler import reminders
from src.scheduler.reminders import TZ, plan_reminders, remind_later_time


def _at(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=TZ)


def test_two_reminders_before_and_on_due_date():
    plan = plan_reminders(date(2026, 11, 5), now=_at(2026, 10, 31, 12), hour=10)
    assert plan == [(_at(2026, 11, 3, 10), "before"), (_at(2026, 11, 5, 10), "due")]


def test_past_reminder_times_are_skipped():
    # Due tomorrow: the "2 days before" time has already passed.
    plan = plan_reminders(date(2026, 11, 1), now=_at(2026, 10, 31, 12), hour=10)
    assert plan == [(_at(2026, 11, 1, 10), "due")]


def test_due_today_after_reminder_hour_gives_no_reminders():
    assert plan_reminders(date(2026, 10, 31), now=_at(2026, 10, 31, 12), hour=10) == []


def test_remind_later_in_daytime():
    assert remind_later_time(_at(2026, 10, 31, 10), hours=4) == _at(2026, 10, 31, 14)


def test_remind_later_never_at_night():
    # 7 PM + 4h = 11 PM -> moved to 9 AM next day.
    assert remind_later_time(_at(2026, 10, 31, 19), hours=4) == _at(2026, 11, 1, 9)


def test_due_reminders_skip_paid_bills(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    unpaid = store.save_bill(1, 100, "electricity", 1850, "2026-11-05", "")
    paid = store.save_bill(1, 100, "water", 300, "2026-11-05", "")
    store.add_reminder(unpaid, 100, 1000.0, "due")
    store.add_reminder(paid, 100, 1000.0, "due")
    store.add_reminder(unpaid, 100, 9999.0, "due")  # not due yet
    store.mark_bill_paid(paid)
    rows = store.due_reminders(now=2000.0)
    assert [r["id"] for r in rows] == [unpaid]
    store.mark_reminder_sent(rows[0]["reminder_id"])
    assert store.due_reminders(now=2000.0) == []


def test_rupees_indian_grouping():
    assert M.rupees(1850) == "₹1,850"
    assert M.rupees(123456.5) == "₹1,23,456.50"

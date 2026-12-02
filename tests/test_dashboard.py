"""Tests for the dashboard's read-only data layer (Phase 11). No Streamlit, no Claude."""
import json
import time
from datetime import datetime, timedelta

import pytest

from dashboard import data
from src.core import config, store


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    store.connect().close()          # create the schema


def _ago(days=0, hours=0):
    return (datetime.now(data.TZ) - timedelta(days=days, hours=hours)).timestamp()


def _seed(elder=1):
    store.save_family(elder, 100, "Ramesh", "926914", time.time() + 3600) \
        if hasattr(store, "save_family") else None
    conn = store.connect()
    conn.execute("INSERT OR REPLACE INTO families (elder_user_id, elder_chat_id, elder_name, code, "
                 "code_expires, created_at) VALUES (?,?,?,?,?,?)",
                 (elder, 100, "Ramesh", "926914", time.time() + 3600, time.time()))
    conn.execute("INSERT INTO family_links (elder_user_id, member_user_id, member_chat_id, "
                 "member_name, elder_label, status, created_at) VALUES (?,?,?,?,?,?,?)",
                 (elder, 2, 200, "Aditi", "Papa", "approved", time.time()))
    # alerts: one scam alerted, one fake-news checked (no alert)
    conn.execute("INSERT INTO alerts (elder_user_id, kind, decision, reason, details, sent_to, ts) "
                 "VALUES (?,?,?,?,?,?,?)",
                 (elder, "scam", "alert", "high risk scam", json.dumps({"risk": "high"}), 1, _ago(hours=2)))
    conn.execute("INSERT INTO alerts (elder_user_id, kind, decision, reason, details, sent_to, ts) "
                 "VALUES (?,?,?,?,?,?,?)",
                 (elder, "fake_news", "no_alert", "explained to user", json.dumps({"verdict": "false"}), 0, _ago(hours=3)))
    # medicine + doses: 2 taken, 1 missed in the last 2 days
    mid = conn.execute("INSERT INTO medicines (user_id, chat_id, name, times, active, created_at) "
                       "VALUES (?,?,?,?,?,?)", (elder, 100, "Amlodipine 5mg", "08:00,20:00", 1, time.time())).lastrowid
    for days, status in [(0, "taken"), (1, "taken"), (1, "missed")]:
        conn.execute("INSERT INTO doses (med_id, user_id, chat_id, scheduled_at, miss_after, status) "
                     "VALUES (?,?,?,?,?,?)", (mid, elder, 100, _ago(days=days), 1800, status))
    # bills: one unpaid due soon, one paid
    conn.execute("INSERT INTO bills (user_id, chat_id, doc_type, amount, due_date, status, created_at) "
                 "VALUES (?,?,?,?,?,?,?)",
                 (elder, 100, "electricity", 1850.0, "2099-01-01", "pending", time.time()))
    conn.execute("INSERT INTO bills (user_id, chat_id, doc_type, amount, due_date, status, created_at) "
                 "VALUES (?,?,?,?,?,?,?)",
                 (elder, 100, "water", 300.0, "2020-01-01", "paid", time.time()))
    conn.commit()
    conn.close()


def test_access_is_gated_by_code(db):
    _seed()
    assert data.elder_by_code("926914").name == "Ramesh"
    assert data.elder_by_code("000000") is None
    assert data.elder_by_code("") is None
    assert [e.user_id for e in data.all_elders()] == [1]
    assert data.members(1) == [{"name": "Aditi", "label": "Papa"}]


def test_week_summary_counts(db):
    _seed()
    s = data.week_summary(1)
    assert s["scams_checked"] == 1 and s["scams_alerted"] == 1
    assert s["fakes_checked"] == 1 and s["family_alerts"] == 1
    assert s["doses_taken"] == 2 and s["doses_missed"] == 1
    assert s["adherence"] == pytest.approx(2 / 3)
    assert s["bills_unpaid"] == 1


def test_timeline_has_reasons_and_no_message_text(db):
    _seed()
    tl = data.alert_timeline(1)
    assert len(tl) == 2 and tl[0]["kind"].startswith("🛡️")      # newest first (scam)
    assert tl[0]["alerted"] and tl[0]["reason"] == "high risk scam" and tl[0]["risk"] == "high"
    assert not tl[1]["alerted"]


def test_adherence_and_bills(db):
    _seed()
    by_day = data.adherence_by_day(1, days=7)
    assert sum(d["taken"] for d in by_day) == 2 and sum(d["missed"] for d in by_day) == 1
    bills = data.upcoming_bills(1)
    assert any(b["status"] == "pending" and b["days_left"] > 0 for b in bills)
    assert any(b["status"] == "paid" for b in bills)


def test_empty_database_does_not_crash(db):
    assert data.all_elders() == []
    s = data.week_summary(999)
    assert s["scams_checked"] == 0 and s["adherence"] is None
    assert data.alert_timeline(999) == [] and data.upcoming_bills(999) == []

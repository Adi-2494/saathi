"""Read-only data layer for the family dashboard (planner Phase 11).

Pure functions over the SQLite the bot already fills — no Streamlit here, so they
can be tested on their own. Everything is per elderly user, and access is gated by
the family CODE in the UI (dashboard/app.py), never by this module.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import List, Optional
from zoneinfo import ZoneInfo

from src.core import config, store

TZ = ZoneInfo(config.TIMEZONE)


def _local(ts: Optional[float]) -> Optional[datetime]:
    return datetime.fromtimestamp(ts, TZ) if ts else None


def _rows(sql: str, params: tuple = ()) -> List[dict]:
    conn = store.connect()
    try:
        return [dict(r) for r in conn.execute(sql, params)]
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Who can be shown
# --------------------------------------------------------------------------- #
@dataclass
class Elder:
    user_id: int
    name: str
    code: str


# In-memory brute-force throttle for the code box (per dashboard process).
_wrong_tries: list = []


class TooManyTries(Exception):
    """Raised when the family-code box has had too many wrong guesses."""


def _throttled(now: float) -> bool:
    global _wrong_tries
    _wrong_tries = [t for t in _wrong_tries if now - t < config.DASHBOARD_TRIES_WINDOW]
    return len(_wrong_tries) >= config.DASHBOARD_MAX_TRIES


def elder_by_code(code: str) -> Optional[Elder]:
    """The elderly user whose CURRENT (non-expired) family code matches.

    Rate-limited and expiry-checked: a 6-digit code is small, so we block brute
    force (DASHBOARD_MAX_TRIES per window) and reject codes past their 24 h life.
    Raises TooManyTries once the limit is hit."""
    import time
    now = time.time()
    code = (code or "").strip()
    if not code:
        return None
    if _throttled(now):
        raise TooManyTries
    # code_expires guards against old codes working forever.
    rows = _rows("SELECT elder_user_id, elder_name, code FROM families "
                 "WHERE code = ? AND code_expires > ?", (code, now))
    if not rows:
        _wrong_tries.append(now)        # count only genuine misses
        return None
    r = rows[0]
    return Elder(r["elder_user_id"], r["elder_name"] or "—", r["code"])


def all_elders() -> List[Elder]:
    """Every elderly user with a family profile (for a local/demo run)."""
    return [Elder(r["elder_user_id"], r["elder_name"] or "—", r["code"] or "")
            for r in _rows("SELECT elder_user_id, elder_name, code FROM families ORDER BY created_at")]


def members(elder_user_id: int) -> List[dict]:
    return [{"name": l["member_name"], "label": l["elder_label"]}
            for l in store.links_of_elder(elder_user_id)]


# --------------------------------------------------------------------------- #
# Cards (this-week summary)
# --------------------------------------------------------------------------- #
def week_summary(elder_user_id: int, days: int = 7) -> dict:
    since = (datetime.now(TZ) - timedelta(days=days)).timestamp()
    a = _rows("SELECT kind, decision FROM alerts WHERE elder_user_id = ? AND ts >= ?",
              (elder_user_id, since))
    scams = [x for x in a if x["kind"] == "scam"]
    fakes = [x for x in a if x["kind"] == "fake_news"]
    doses = _rows("SELECT d.status FROM doses d JOIN medicines m ON m.id = d.med_id "
                  "WHERE m.user_id = ? AND d.scheduled_at >= ?", (elder_user_id, since))
    taken = sum(x["status"] == "taken" for x in doses)
    missed = sum(x["status"] == "missed" for x in doses)
    bills = _rows("SELECT status FROM bills WHERE user_id = ?", (elder_user_id,))
    return {
        "days": days,
        "scams_checked": len(scams),
        "scams_alerted": sum(x["decision"] == "alert" for x in scams),
        "fakes_checked": len(fakes),
        "family_alerts": sum(x["decision"] == "alert" for x in a),
        "doses_taken": taken,
        "doses_missed": missed,
        "adherence": (taken / (taken + missed)) if (taken + missed) else None,
        "bills_unpaid": sum(b["status"] != "paid" for b in bills),
    }


# --------------------------------------------------------------------------- #
# Alert timeline (with reasons — the research story)
# --------------------------------------------------------------------------- #
_KIND_LABEL = {"scam": "🛡️ Scam check", "fake_news": "📰 Fake-news check",
               "missed_dose": "💊 Missed medicine", "bill_due": "🧾 Bill due"}


def alert_timeline(elder_user_id: int, limit: int = 50) -> List[dict]:
    out = []
    for r in _rows("SELECT * FROM alerts WHERE elder_user_id = ? ORDER BY ts DESC LIMIT ?",
                   (elder_user_id, limit)):
        try:
            details = json.loads(r["details"] or "{}")
        except ValueError:
            details = {}
        when = _local(r["ts"])
        out.append({
            "when": when.strftime("%d %b, %I:%M %p") if when else "—",
            "kind": _KIND_LABEL.get(r["kind"], r["kind"]),
            "alerted": r["decision"] == "alert",
            "sent_to": r["sent_to"],
            "reason": r["reason"] or "",
            "risk": details.get("risk") or details.get("verdict") or "",
        })
    return out


# --------------------------------------------------------------------------- #
# Medicine adherence
# --------------------------------------------------------------------------- #
def medicines(elder_user_id: int) -> List[dict]:
    return _rows("SELECT name, times, active FROM medicines WHERE user_id = ? ORDER BY active DESC, id",
                 (elder_user_id,))


def dose_history(elder_user_id: int, days: int = 14) -> List[dict]:
    """One row per dose in the window (for the adherence chart)."""
    since = (datetime.now(TZ) - timedelta(days=days)).timestamp()
    out = []
    for r in _rows("SELECT d.scheduled_at, d.status, m.name FROM doses d "
                   "JOIN medicines m ON m.id = d.med_id "
                   "WHERE m.user_id = ? AND d.scheduled_at >= ? ORDER BY d.scheduled_at",
                   (elder_user_id, since)):
        when = _local(r["scheduled_at"])
        out.append({"date": when.date().isoformat() if when else "—",
                    "time": when.strftime("%I:%M %p") if when else "—",
                    "medicine": r["name"], "status": r["status"]})
    return out


def adherence_by_day(elder_user_id: int, days: int = 14) -> List[dict]:
    """Taken / missed counts per day (for a simple bar chart)."""
    per: dict = {}
    for d in dose_history(elder_user_id, days):
        if d["status"] in ("taken", "missed"):
            day = per.setdefault(d["date"], {"date": d["date"], "taken": 0, "missed": 0})
            day[d["status"]] += 1
    return [per[k] for k in sorted(per)]


# --------------------------------------------------------------------------- #
# Bills
# --------------------------------------------------------------------------- #
def upcoming_bills(elder_user_id: int) -> List[dict]:
    today = date.today()
    out = []
    for r in _rows("SELECT doc_type, amount, due_date, status FROM bills WHERE user_id = ? "
                   "ORDER BY due_date", (elder_user_id,)):
        days_left = None
        if r["due_date"]:
            try:
                days_left = (date.fromisoformat(r["due_date"]) - today).days
            except ValueError:
                pass
        out.append({"type": r["doc_type"], "amount": r["amount"], "due_date": r["due_date"],
                    "status": r["status"], "days_left": days_left})
    return out


# --------------------------------------------------------------------------- #
# Learning loop (how the bot is improving)
# --------------------------------------------------------------------------- #
def learning_stats() -> dict:
    return {"lessons": store.lesson_counts()}

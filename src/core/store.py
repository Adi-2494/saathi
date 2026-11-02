"""SQLite storage — the bot's memory on disk.

For Phase 3 we store every routed message (redacted) plus the routing result, so
we can later show it on the dashboard and study the router's behaviour. Later
phases add more tables (families, medicines, reminders, alerts).

We store ONLY redacted text (never the raw personal version).
"""
from __future__ import annotations

import sqlite3
import time
from typing import Any, Optional

from . import config


def connect() -> sqlite3.Connection:
    """Open the shared SQLite database and ensure tables exist."""
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    _ensure_schema(conn)
    return conn


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS messages (
               id            INTEGER PRIMARY KEY AUTOINCREMENT,
               user_id       INTEGER,
               ts            REAL,
               input_type    TEXT,     -- text | image | voice
               language      TEXT,     -- hi | en | hinglish | unknown
               text_redacted TEXT,     -- redacted text only
               route_type    TEXT,     -- scam | fake_news | bill_or_letter | medicine | normal
               route_conf    REAL,
               route_source  TEXT,     -- rule | llm
               route_reason  TEXT
           )"""
    )
    # Consent survives bot restarts: a user who agreed once must not be asked
    # to type /agree again every time the bot is restarted.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS consents (
               user_id     INTEGER PRIMARY KEY,
               agreed_at   REAL
           )"""
    )
    # Bills the user sent us (Phase 5). status: pending | paid.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS bills (
               id            INTEGER PRIMARY KEY AUTOINCREMENT,
               user_id       INTEGER,
               chat_id       INTEGER,
               doc_type      TEXT,
               amount        REAL,
               due_date      TEXT,     -- YYYY-MM-DD
               action_needed TEXT,
               status        TEXT DEFAULT 'pending',
               created_at    REAL,
               paid_at       REAL
           )"""
    )
    # One row per reminder to send. Kept in SQLite so reminders survive restarts.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS reminders (
               id        INTEGER PRIMARY KEY AUTOINCREMENT,
               bill_id   INTEGER,
               chat_id   INTEGER,
               remind_at REAL,      -- unix time
               kind      TEXT,      -- before | due | later | test
               sent      INTEGER DEFAULT 0
           )"""
    )
    # Medicines with the DOCTOR-GIVEN times (Phase 6). The bot never chooses doses.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS medicines (
               id         INTEGER PRIMARY KEY AUTOINCREMENT,
               user_id    INTEGER,
               chat_id    INTEGER,
               name       TEXT,      -- as entered, e.g. "Amlodipine 5mg"
               times      TEXT,      -- "08:00,20:00" (local time)
               active     INTEGER DEFAULT 1,
               created_at REAL
           )"""
    )
    # Added later: last day of a course ("x 5 days" on a prescription); NULL = ongoing.
    # ALTER fails harmlessly if the column already exists (older databases need it).
    try:
        conn.execute("ALTER TABLE medicines ADD COLUMN end_date TEXT")
    except sqlite3.OperationalError:
        pass
    # One row per scheduled dose. status: pending | taken | taken_late | missed | not_sent
    #   missed   = reminder was sent, no ✅ within the window (-> family alert, Phase 7)
    #   not_sent = the bot was off at dose time, so we can't call it "missed"
    conn.execute(
        """CREATE TABLE IF NOT EXISTS doses (
               id           INTEGER PRIMARY KEY AUTOINCREMENT,
               med_id       INTEGER,
               user_id      INTEGER,
               chat_id      INTEGER,
               scheduled_at REAL,
               miss_after   REAL,      -- seconds after scheduled_at before "missed"
               sent         INTEGER DEFAULT 0,
               status       TEXT DEFAULT 'pending',
               taken_at     REAL,
               UNIQUE (med_id, scheduled_at)
           )"""
    )
    conn.commit()


def save_consent(user_id: int) -> None:
    """Record that this Telegram user agreed (idempotent)."""
    conn = connect()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO consents (user_id, agreed_at) VALUES (?, ?)",
            (user_id, time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def has_consent(user_id: int) -> bool:
    """True if this Telegram user agreed at some point."""
    conn = connect()
    try:
        row = conn.execute("SELECT 1 FROM consents WHERE user_id = ?", (user_id,)).fetchone()
        return row is not None
    finally:
        conn.close()


def save_routed(msg: Any, result: Any, user_id: Optional[int] = None) -> int:
    """Insert one routed message. Returns the new row id."""
    conn = connect()
    try:
        cur = conn.execute(
            """INSERT INTO messages
                 (user_id, ts, input_type, language, text_redacted,
                  route_type, route_conf, route_source, route_reason)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                time.time(),
                getattr(msg, "input_type", None),
                getattr(msg, "language", None),
                getattr(msg, "text", None),
                getattr(result, "type", None),
                getattr(result, "confidence", None),
                getattr(result, "source", None),
                getattr(result, "reason", None),
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Bills + reminders (Phase 5)
# --------------------------------------------------------------------------- #
def save_bill(user_id: Optional[int], chat_id: int, doc_type: str, amount: Optional[float],
              due_date: Optional[str], action_needed: str) -> int:
    """Insert a pending bill. Returns its id."""
    conn = connect()
    try:
        cur = conn.execute(
            """INSERT INTO bills (user_id, chat_id, doc_type, amount, due_date,
                                  action_needed, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)""",
            (user_id, chat_id, doc_type, amount, due_date, action_needed, time.time()),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def get_bill(bill_id: int) -> Optional[sqlite3.Row]:
    conn = connect()
    try:
        return conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
    finally:
        conn.close()


def mark_bill_paid(bill_id: int) -> None:
    """Mark paid; pending reminders for it are then skipped automatically."""
    conn = connect()
    try:
        conn.execute("UPDATE bills SET status = 'paid', paid_at = ? WHERE id = ?",
                     (time.time(), bill_id))
        conn.commit()
    finally:
        conn.close()


def add_reminder(bill_id: int, chat_id: int, remind_at: float, kind: str) -> int:
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO reminders (bill_id, chat_id, remind_at, kind) VALUES (?, ?, ?, ?)",
            (bill_id, chat_id, remind_at, kind),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def due_reminders(now: float) -> list:
    """Unsent reminders whose time has come, for bills that are still unpaid."""
    conn = connect()
    try:
        return conn.execute(
            """SELECT r.id AS reminder_id, r.kind, r.chat_id, b.*
                 FROM reminders r JOIN bills b ON b.id = r.bill_id
                WHERE r.sent = 0 AND r.remind_at <= ? AND b.status = 'pending'
                ORDER BY r.remind_at""",
            (now,),
        ).fetchall()
    finally:
        conn.close()


def mark_reminder_sent(reminder_id: int) -> None:
    conn = connect()
    try:
        conn.execute("UPDATE reminders SET sent = 1 WHERE id = ?", (reminder_id,))
        conn.commit()
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Medicines + doses (Phase 6)
# --------------------------------------------------------------------------- #
def add_medicine(user_id: int, chat_id: int, name: str, times: list,
                 active: bool = True, end_date: Optional[str] = None) -> int:
    """end_date: 'YYYY-MM-DD' last day of a course, or None for ongoing."""
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO medicines (user_id, chat_id, name, times, active, created_at, end_date) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, chat_id, name, ",".join(times), 1 if active else 0, time.time(), end_date),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def list_medicines(user_id: Optional[int] = None) -> list:
    """Active medicines (of one user, or of everyone for the scheduler)."""
    conn = connect()
    try:
        if user_id is None:
            return conn.execute("SELECT * FROM medicines WHERE active = 1").fetchall()
        return conn.execute("SELECT * FROM medicines WHERE active = 1 AND user_id = ? "
                            "ORDER BY id", (user_id,)).fetchall()
    finally:
        conn.close()


def deactivate_medicine(med_id: int, user_id: int) -> bool:
    """Remove a medicine from the user's list (kept in the DB for history)."""
    conn = connect()
    try:
        cur = conn.execute("UPDATE medicines SET active = 0 WHERE id = ? AND user_id = ?",
                           (med_id, user_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_medicine(med_id: int) -> Optional[sqlite3.Row]:
    conn = connect()
    try:
        return conn.execute("SELECT * FROM medicines WHERE id = ?", (med_id,)).fetchone()
    finally:
        conn.close()


def ensure_dose(med_id: int, user_id: int, chat_id: int, scheduled_at: float,
                miss_after: float) -> None:
    """Create the dose row if it doesn't exist yet (safe to call every run)."""
    conn = connect()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO doses (med_id, user_id, chat_id, scheduled_at, miss_after) "
            "VALUES (?, ?, ?, ?, ?)",
            (med_id, user_id, chat_id, scheduled_at, miss_after),
        )
        conn.commit()
    finally:
        conn.close()


def get_dose(dose_id: int) -> Optional[sqlite3.Row]:
    conn = connect()
    try:
        return conn.execute(
            "SELECT d.*, m.name FROM doses d JOIN medicines m ON m.id = d.med_id WHERE d.id = ?",
            (dose_id,)).fetchone()
    finally:
        conn.close()


def doses_to_send(now: float) -> list:
    """Pending, unsent doses whose time has come (and not yet too late)."""
    conn = connect()
    try:
        return conn.execute(
            """SELECT d.*, m.name FROM doses d JOIN medicines m ON m.id = d.med_id
                WHERE d.status = 'pending' AND d.sent = 0
                  AND d.scheduled_at <= ? AND d.scheduled_at + d.miss_after > ?
                ORDER BY d.scheduled_at""", (now, now)).fetchall()
    finally:
        conn.close()


def doses_overdue(now: float) -> list:
    """Pending doses past their window (both sent and never sent)."""
    conn = connect()
    try:
        return conn.execute(
            """SELECT d.*, m.name FROM doses d JOIN medicines m ON m.id = d.med_id
                WHERE d.status = 'pending' AND d.scheduled_at + d.miss_after <= ?""",
            (now,)).fetchall()
    finally:
        conn.close()


def set_dose(dose_id: int, status: Optional[str] = None, sent: Optional[bool] = None,
             taken_at: Optional[float] = None) -> None:
    conn = connect()
    try:
        if status is not None:
            conn.execute("UPDATE doses SET status = ? WHERE id = ?", (status, dose_id))
        if sent is not None:
            conn.execute("UPDATE doses SET sent = ? WHERE id = ?", (1 if sent else 0, dose_id))
        if taken_at is not None:
            conn.execute("UPDATE doses SET taken_at = ? WHERE id = ?", (taken_at, dose_id))
        conn.commit()
    finally:
        conn.close()


def dose_counts(user_id: int, since: float) -> dict:
    """{status: count} for a user's doses since a time (for the dashboard / alerts)."""
    conn = connect()
    try:
        rows = conn.execute("SELECT status, COUNT(*) FROM doses WHERE user_id = ? AND "
                            "scheduled_at >= ? GROUP BY status", (user_id, since)).fetchall()
        return {r[0]: r[1] for r in rows}
    finally:
        conn.close()

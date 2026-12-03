"""SQLite storage — the bot's memory on disk.

For Phase 3 we store every routed message (redacted) plus the routing result, so
we can later show it on the dashboard and study the router's behaviour. Later
phases add more tables (families, medicines, reminders, alerts).

We store ONLY redacted text (never the raw personal version).
"""
from __future__ import annotations

import os
import sqlite3
import time
from typing import Any, Optional

from . import config


def connect() -> sqlite3.Connection:
    """Open the shared SQLite database and ensure tables exist."""
    new = not os.path.exists(config.DB_PATH)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    if new:
        # The DB holds redacted message text and family links — keep it owner-only
        # (0600) so other local users can't read it. Best-effort (no-op on Windows).
        try:
            os.chmod(config.DB_PATH, 0o600)
        except OSError:
            pass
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
    # --- Family linking + alerts (Phase 7) ---
    # One row per elderly user: their join code and their alert settings (JSON).
    conn.execute(
        """CREATE TABLE IF NOT EXISTS families (
               elder_user_id INTEGER PRIMARY KEY,
               elder_chat_id INTEGER,
               elder_name    TEXT,
               code          TEXT,
               code_expires  REAL,
               settings      TEXT,     -- JSON: alert policy settings for this family
               created_at    REAL
           )"""
    )
    # A family member linked to an elderly user. status: pending | approved | rejected
    conn.execute(
        """CREATE TABLE IF NOT EXISTS family_links (
               id             INTEGER PRIMARY KEY AUTOINCREMENT,
               elder_user_id  INTEGER,
               member_user_id INTEGER,
               member_chat_id INTEGER,
               member_name    TEXT,
               elder_label    TEXT,      -- what the member calls the elder, e.g. "Papa"
               status         TEXT DEFAULT 'pending',
               created_at     REAL,
               UNIQUE (elder_user_id, member_user_id)
           )"""
    )
    # EVERY alert decision (alert or not) with its reason: data for the PhD
    # deferral research. ref = what it was about (scam message id, dose id, bill id).
    conn.execute(
        """CREATE TABLE IF NOT EXISTS alerts (
               id            INTEGER PRIMARY KEY AUTOINCREMENT,
               elder_user_id INTEGER,
               kind          TEXT,      -- scam | missed_dose | bill_due | fake_news
               ref_id        INTEGER,
               decision      TEXT,      -- alert | no_alert
               reason        TEXT,
               details       TEXT,      -- JSON: risk, confidence, medicine, amount ...
               sent_to       INTEGER DEFAULT 0,  -- how many family members got it
               ts            REAL
           )"""
    )
    # --- Learning loop: scam / fact-check answers to learn from ---
    # Only REDACTED text is stored. A human reviews every row
    # (scripts/review_scam_lessons.py) before anything changes the bot.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS scam_lessons (
               id         INTEGER PRIMARY KEY AUTOINCREMENT,
               user_id    INTEGER,
               kind       TEXT,      -- scam | fake_news
               source     TEXT,      -- feedback_wrong | feedback_right | rules_missed
               text       TEXT,      -- redacted message text
               bot_risk   TEXT,      -- what the bot answered (risk or fact-check verdict)
               rule_risk  TEXT,
               llm_risk   TEXT,
               scam_type  TEXT,
               details    TEXT,      -- JSON: signals, reasons
               status     TEXT DEFAULT 'pending',  -- pending | confirmed | pattern_added |
                                                   -- example_added | not_scam | skipped
               note       TEXT,
               ts         REAL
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


# --------------------------------------------------------------------------- #
# Family + alerts (Phase 7)
# --------------------------------------------------------------------------- #
def get_family(elder_user_id: int) -> Optional[sqlite3.Row]:
    conn = connect()
    try:
        return conn.execute("SELECT * FROM families WHERE elder_user_id = ?",
                            (elder_user_id,)).fetchone()
    finally:
        conn.close()


def upsert_family(elder_user_id: int, elder_chat_id: int, elder_name: str,
                  code: str, code_expires: float) -> None:
    """Create the family (or give it a new code). Settings are kept."""
    conn = connect()
    try:
        conn.execute(
            """INSERT INTO families (elder_user_id, elder_chat_id, elder_name, code,
                                     code_expires, settings, created_at)
               VALUES (?, ?, ?, ?, ?, '{}', ?)
               ON CONFLICT(elder_user_id) DO UPDATE SET
                 elder_chat_id = excluded.elder_chat_id, elder_name = excluded.elder_name,
                 code = excluded.code, code_expires = excluded.code_expires""",
            (elder_user_id, elder_chat_id, elder_name, code, code_expires, time.time()))
        conn.commit()
    finally:
        conn.close()


def family_by_code(code: str, now: float) -> Optional[sqlite3.Row]:
    conn = connect()
    try:
        return conn.execute("SELECT * FROM families WHERE code = ? AND code_expires > ?",
                            (code, now)).fetchone()
    finally:
        conn.close()


def code_in_use(code: str, now: float) -> bool:
    return family_by_code(code, now) is not None


def set_family_settings(elder_user_id: int, settings_json: str) -> None:
    conn = connect()
    try:
        conn.execute("UPDATE families SET settings = ? WHERE elder_user_id = ?",
                     (settings_json, elder_user_id))
        conn.commit()
    finally:
        conn.close()


def add_link(elder_user_id: int, member_user_id: int, member_chat_id: int,
             member_name: str, elder_label: str) -> int:
    """Create (or re-open) a PENDING link. Returns its id."""
    conn = connect()
    try:
        conn.execute(
            """INSERT INTO family_links (elder_user_id, member_user_id, member_chat_id,
                                         member_name, elder_label, status, created_at)
               VALUES (?, ?, ?, ?, ?, 'pending', ?)
               ON CONFLICT(elder_user_id, member_user_id) DO UPDATE SET
                 member_chat_id = excluded.member_chat_id, member_name = excluded.member_name,
                 elder_label = excluded.elder_label, status = 'pending',
                 created_at = excluded.created_at""",
            (elder_user_id, member_user_id, member_chat_id, member_name, elder_label, time.time()))
        conn.commit()
        return int(conn.execute("SELECT id FROM family_links WHERE elder_user_id = ? AND "
                                "member_user_id = ?", (elder_user_id, member_user_id)).fetchone()[0])
    finally:
        conn.close()


def get_link(link_id: int) -> Optional[sqlite3.Row]:
    conn = connect()
    try:
        return conn.execute("SELECT * FROM family_links WHERE id = ?", (link_id,)).fetchone()
    finally:
        conn.close()


def set_link_status(link_id: int, status: str) -> None:
    conn = connect()
    try:
        conn.execute("UPDATE family_links SET status = ? WHERE id = ?", (status, link_id))
        conn.commit()
    finally:
        conn.close()


def links_of_elder(elder_user_id: int, status: str = "approved") -> list:
    conn = connect()
    try:
        return conn.execute("SELECT * FROM family_links WHERE elder_user_id = ? AND status = ? "
                            "ORDER BY id", (elder_user_id, status)).fetchall()
    finally:
        conn.close()


def links_of_member(member_user_id: int) -> list:
    """Elderly users this person gets alerts about (approved links)."""
    conn = connect()
    try:
        return conn.execute("SELECT * FROM family_links WHERE member_user_id = ? AND "
                            "status = 'approved' ORDER BY id", (member_user_id,)).fetchall()
    finally:
        conn.close()


def log_alert(elder_user_id: int, kind: str, ref_id: Optional[int], decision: str,
              reason: str, details_json: str, sent_to: int = 0) -> int:
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO alerts (elder_user_id, kind, ref_id, decision, reason, details, "
            "sent_to, ts) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (elder_user_id, kind, ref_id, decision, reason, details_json, sent_to, time.time()))
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def set_alert_sent(alert_id: int, sent_to: int) -> None:
    conn = connect()
    try:
        conn.execute("UPDATE alerts SET sent_to = ? WHERE id = ?", (sent_to, alert_id))
        conn.commit()
    finally:
        conn.close()


def alert_logged(kind: str, ref_id: int) -> bool:
    """Was a decision about this item already made? (stops repeat bill alerts)"""
    conn = connect()
    try:
        return conn.execute("SELECT 1 FROM alerts WHERE kind = ? AND ref_id = ?",
                            (kind, ref_id)).fetchone() is not None
    finally:
        conn.close()


def unpaid_bills_due_by(last_day: str) -> list:
    """Pending bills due on or before `last_day` (YYYY-MM-DD)."""
    conn = connect()
    try:
        return conn.execute("SELECT * FROM bills WHERE status = 'pending' AND due_date IS NOT NULL "
                            "AND due_date <= ? AND doc_type != 'test'", (last_day,)).fetchall()
    finally:
        conn.close()



# --- Learning loop ---
def add_lesson(user_id: int, kind: str, source: str, text: str, bot_risk: str = "",
               rule_risk: str = "", llm_risk: str = "", scam_type: str = "",
               details_json: str = "{}", status: str = "pending") -> int:
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO scam_lessons (user_id, kind, source, text, bot_risk, rule_risk, llm_risk, "
            "scam_type, details, status, ts) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, kind, source, text, bot_risk, rule_risk, llm_risk, scam_type,
             details_json, status, time.time()))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def lessons(status: str = "pending") -> list:
    conn = connect()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM scam_lessons WHERE status = ? ORDER BY id", (status,))]
    finally:
        conn.close()


def lesson_counts() -> dict:
    conn = connect()
    try:
        return {r[0]: r[1] for r in conn.execute(
            "SELECT status, COUNT(*) FROM scam_lessons GROUP BY status")}
    finally:
        conn.close()


def set_lesson_status(lesson_id: int, status: str, note: str = "") -> None:
    conn = connect()
    try:
        conn.execute("UPDATE scam_lessons SET status = ?, note = ? WHERE id = ?",
                     (status, note, lesson_id))
        conn.commit()
    finally:
        conn.close()

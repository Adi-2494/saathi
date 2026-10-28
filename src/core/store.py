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
    conn.commit()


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

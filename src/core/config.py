"""Central configuration — the ONE place that reads the .env file.

Why a single config module: every other file imports its settings from here,
so there is exactly one place that knows about environment variables. Change a
setting once and the whole app sees it.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Project root = three levels up from this file:
#   src/core/config.py  ->  src/core  ->  src  ->  <project root>
ROOT = Path(__file__).resolve().parents[2]

# Load variables from the project-root .env (silently does nothing if absent).
load_dotenv(ROOT / ".env")

# --- Telegram ---
TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")

# --- Which AI backend: "claude_code" (default) or "ollama" ---
LLM_BACKEND: str = os.getenv("LLM_BACKEND", "claude_code")

# --- Claude Code headless model names ---
CLAUDE_FAST_MODEL: str = os.getenv("CLAUDE_FAST_MODEL", "haiku")   # routing/classification
CLAUDE_GOOD_MODEL: str = os.getenv("CLAUDE_GOOD_MODEL", "sonnet")  # explanations

# --- Ollama: free local AI on this Mac ---
# Used when LLM_BACKEND=ollama, AND as an automatic BACKUP when Claude is
# unavailable (usage limit, logged out, errors) if OLLAMA_FALLBACK is on.
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_URL: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_FALLBACK: bool = os.getenv("OLLAMA_FALLBACK", "on").lower() in ("1", "on", "true", "yes")
# The first call loads the model into memory, which can take ~30 s.
OLLAMA_TIMEOUT_SECONDS: int = int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))
# After a usage limit / logout, don't try Claude again for this long (each failed
# try costs seconds); meanwhile everything goes straight to the backup.
CLAUDE_PAUSE_MINUTES: int = int(os.getenv("CLAUDE_PAUSE_MINUTES", "15"))

# --- Timeouts ---
LLM_TIMEOUT_SECONDS: int = int(os.getenv("LLM_TIMEOUT_SECONDS", "60"))

# --- Data / database locations ---
DATA_DIR: Path = ROOT / "data"
# DB_PATH may be relative in .env; resolve it against the project root.
_db = os.getenv("DB_PATH", "saathi.db")
DB_PATH: Path = Path(_db) if os.path.isabs(_db) else (ROOT / _db)


# --- Photos: hybrid OCR ---
# "on": if Tesseract is unsure, Claude reads a copy of the photo with personal
# data blacked out. "off": Tesseract only (fully offline).
VISION_OCR: bool = os.getenv("VISION_OCR", "on").lower() in ("1", "on", "true", "yes")

# --- Reminders (Phase 5) ---
# All reminder times are in the user's local time (India by default).
TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Kolkata")
REMINDER_HOUR: int = int(os.getenv("REMINDER_HOUR", "10"))          # 10 AM reminders
REMIND_LATER_HOURS: int = int(os.getenv("REMIND_LATER_HOURS", "4"))  # "⏰ Remind later"


# --- Medicine reminders (Phase 6) ---
# No ✅ within this many minutes after a dose reminder -> recorded as "missed".
DOSE_MISS_MINUTES: int = int(os.getenv("DOSE_MISS_MINUTES", "30"))


# Clock times for prescription slots: "1-0-1" = morning + night, "BD" = twice, ...
DOSE_SLOT_TIMES: dict = dict(
    pair.split("=") for pair in os.getenv(
        "DOSE_SLOT_TIMES",
        "morning=08:00,afternoon=14:00,evening=18:00,night=21:00,bedtime=22:00").split(","))


def is_configured() -> bool:
    """True when the bot token is present. Used to fail early with a clear message."""
    return bool(TELEGRAM_BOT_TOKEN)


# --- Fact-check helper (Phase 8) ---
# Free key from Google Cloud ("Fact Check Tools API"). Only used by
# scripts/fetch_factchecks_google_api.py to BUILD the database, never by the bot.
GOOGLE_FACTCHECK_API_KEY: str = os.getenv("GOOGLE_FACTCHECK_API_KEY", "")
FACTCHECK_FILE: Path = DATA_DIR / "factchecks" / "factchecks.jsonl"
FACTCHECK_INDEX_DIR: Path = DATA_DIR / "factchecks" / "chroma"
# Multilingual (Hindi + English + Hinglish) sentence embeddings, runs locally.
EMBED_MODEL: str = os.getenv("EMBED_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
# Cosine similarity a fact-check must reach before Claude is even asked
# "is this the same claim?". Below it -> "couldn't verify".
FACTCHECK_MIN_SIMILARITY: float = float(os.getenv("FACTCHECK_MIN_SIMILARITY", "0.55"))


# --- Optional scam classifier (Phase 10) ---
# "on" adds the trained classifier as ONE extra signal in the scam helper.
# Off by default: it's trained on English SMS (domain gap), so it's opt-in until
# validated on the golden set (scripts.compare_scam_configs).
SCAM_CLASSIFIER: bool = os.getenv("SCAM_CLASSIFIER", "off").lower() in ("1", "on", "true", "yes")
# A message needs at least this scam probability before it counts as a signal.
SCAM_CLASSIFIER_THRESHOLD: float = float(os.getenv("SCAM_CLASSIFIER_THRESHOLD", "0.75"))


# --- Dashboard security (Phase 11) ---
# "Local/demo mode" (view any profile without a family code) is OFF unless this is
# set — it must never be on for a hosted dashboard.
DASHBOARD_DEMO: bool = os.getenv("DASHBOARD_DEMO", "off").lower() in ("1", "on", "true", "yes")
# Optional shared secret: if set, the dashboard asks for it before anything is shown.
DASHBOARD_TOKEN: str = os.getenv("DASHBOARD_TOKEN", "")
# Brute-force limit for the family-code box on the dashboard.
DASHBOARD_MAX_TRIES: int = int(os.getenv("DASHBOARD_MAX_TRIES", "5"))
DASHBOARD_TRIES_WINDOW: int = int(os.getenv("DASHBOARD_TRIES_WINDOW", "900"))  # 15 min


# --- Bot abuse throttle (per Telegram user) ---
# Caps how many messages/photos/voice notes one user can trigger in a window, so a
# flood can't run up Claude usage or overload the bot. Generous for a real user.
BOT_RATE_MAX: int = int(os.getenv("BOT_RATE_MAX", "20"))
BOT_RATE_WINDOW: int = int(os.getenv("BOT_RATE_WINDOW", "60"))  # seconds

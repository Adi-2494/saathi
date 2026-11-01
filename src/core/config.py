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

# --- Ollama fallback (only used when LLM_BACKEND=ollama) ---
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.1")
OLLAMA_URL: str = os.getenv("OLLAMA_URL", "http://localhost:11434")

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


def is_configured() -> bool:
    """True when the bot token is present. Used to fail early with a clear message."""
    return bool(TELEGRAM_BOT_TOKEN)

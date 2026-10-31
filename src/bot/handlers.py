"""Telegram command/message handlers.

Phase 1: /start (consent) and /agree.
Phase 2: text, photo and voice handlers that turn any input into ONE Message and
echo back "I read: ...". (Routing + helpers come in later phases.)
"""
from __future__ import annotations

import os
from pathlib import Path

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from ..core import config, redact, store
from ..helpers import scam
from ..router import router
from ..understand import language, ocr, speech
from ..understand.message import Message
from . import messages_hi_en as M

# Where downloaded photos/voice notes are saved (gitignored, under data/private).
_INCOMING = config.DATA_DIR / "private" / "incoming"


def _consented(context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Phase-1 in-memory consent check (Phase 7 will persist it per user)."""
    return bool(context.user_data.get("consented"))


async def _echo_message(update: Update, msg: Message) -> None:
    """Understand -> route -> store -> reply (Phase 3).

    The helpers in later phases will replace the generic 'this looks like'
    line with real help (scam risk, bill reminder, etc.).
    """
    if not msg.text:
        await update.message.reply_text(M.COULD_NOT_READ)
        return

    # Route the message (rules first, Claude for unclear cases).
    result = router.route(msg)

    # Store the redacted message + routing result (never crash on DB errors).
    try:
        user_id = update.effective_user.id if update.effective_user else None
        store.save_routed(msg, result, user_id=user_id)
    except Exception:
        pass

    # Dispatch to the right helper. (More helpers are added in later phases.)
    if result.type == "scam":
        verdict = scam.analyze(msg.text, msg.redaction_flags, msg.language)
        reply = f"{M.READ_PREFIX}\n{msg.text}\n\n{M.scam_reply(verdict, msg.language)}"
    else:
        reply = f"{M.READ_PREFIX}\n{msg.text}\n\n{M.routed_line(result.type, result.reason)}"

    await update.message.reply_text(reply)


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/start -> show the Hindi + English consent message."""
    if update.message:
        await update.message.reply_text(M.CONSENT, parse_mode=ParseMode.MARKDOWN)


async def agree(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/agree -> record consent (in-memory for now) and confirm."""
    if update.message:
        context.user_data["consented"] = True
        await update.message.reply_text(M.AGREED)


# --------------------------------------------------------------------------- #
# Message inputs (Phase 2)
# --------------------------------------------------------------------------- #
async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Plain text -> detect language, redact, echo."""
    if not update.message or not update.message.text:
        return
    if not _consented(context):
        await update.message.reply_text(M.PLEASE_AGREE)
        return
    try:
        raw = update.message.text
        lang = language.detect(raw)
        clean, flags = redact.redact(raw)
        msg = Message(
            text=clean, input_type="text", language=lang,
            raw_text=raw, redaction_flags=flags,
        )
        await _echo_message(update, msg)
    except Exception:
        await update.message.reply_text(M.ERROR)


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Photo -> download -> OCR -> detect language -> redact -> echo."""
    if not update.message or not update.message.photo:
        return
    if not _consented(context):
        await update.message.reply_text(M.PLEASE_AGREE)
        return
    try:
        os.makedirs(_INCOMING, exist_ok=True)
        # photo[-1] is the highest-resolution version Telegram sent.
        tg_file = await update.message.photo[-1].get_file()
        dest = str(_INCOMING / f"{tg_file.file_unique_id}.jpg")
        await tg_file.download_to_drive(dest)

        raw = ocr.image_to_text(dest)
        lang = language.detect(raw)
        clean, flags = redact.redact(raw)
        msg = Message(
            text=clean, input_type="image", language=lang,
            file_path=dest, raw_text=raw, redaction_flags=flags,
        )
        await _echo_message(update, msg)
    except Exception:
        await update.message.reply_text(M.ERROR)


async def on_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Voice note -> download .ogg -> transcribe -> redact -> echo."""
    voice = update.message.voice if update.message else None
    if not voice:
        return
    if not _consented(context):
        await update.message.reply_text(M.PLEASE_AGREE)
        return
    try:
        await update.message.reply_text(M.TRANSCRIBING)
        os.makedirs(_INCOMING, exist_ok=True)
        tg_file = await voice.get_file()
        dest = str(_INCOMING / f"{tg_file.file_unique_id}.ogg")
        await tg_file.download_to_drive(dest)

        raw, detected = speech.transcribe(dest)
        # Prefer our own detector on the transcript; fall back to Whisper's guess.
        lang = language.detect(raw) if raw else detected
        clean, flags = redact.redact(raw)
        msg = Message(
            text=clean, input_type="voice", language=lang,
            file_path=dest, raw_text=raw, redaction_flags=flags,
        )
        await _echo_message(update, msg)
    except Exception:
        await update.message.reply_text(M.ERROR)


def register(app: Application) -> None:
    """Attach all handlers to the application."""
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("agree", agree))
    # Non-command text:
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.VOICE, on_voice))

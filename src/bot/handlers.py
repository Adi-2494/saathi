"""Telegram command/message handlers.

Phase 1: /start (consent) and /agree.
Phase 2: text, photo and voice handlers that turn any input into ONE Message and
echo back "I read: ...". (Routing + helpers come in later phases.)
"""
from __future__ import annotations

import asyncio
import logging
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

# Errors are still answered politely, but the real cause is printed in the
# terminal so we can fix it (a silent "couldn't read that" hides the bug).
log = logging.getLogger(__name__)

# Where downloaded photos/voice notes are saved (gitignored, under data/private).
_INCOMING = config.DATA_DIR / "private" / "incoming"


def _consented(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Has this user agreed? Checks memory first, then the database (survives restarts)."""
    if context.user_data.get("consented"):
        return True
    user = update.effective_user
    try:
        if user and store.has_consent(user.id):
            context.user_data["consented"] = True
            return True
    except Exception:
        log.warning("could not read consent from the database", exc_info=True)
    return False


async def _echo_message(update: Update, msg: Message) -> None:
    """Understand -> route -> store -> reply (Phase 3).

    The helpers in later phases will replace the generic 'this looks like'
    line with real help (scam risk, bill reminder, etc.).
    """
    if not msg.text:
        await update.message.reply_text(M.COULD_NOT_READ)
        return

    # Claude can take several seconds: tell the user right away that we're on it,
    # then replace this message with the answer.
    status = await update.message.reply_text(M.CHECKING)

    # Route the message (rules first, Claude for unclear cases). Claude runs as a
    # blocking subprocess, so run it in a thread to keep the bot responsive.
    result = await asyncio.to_thread(router.route, msg)

    # Store the redacted message + routing result (never crash on DB errors).
    try:
        user_id = update.effective_user.id if update.effective_user else None
        store.save_routed(msg, result, user_id=user_id)
    except Exception:
        pass

    # Dispatch to the right helper. (More helpers are added in later phases.)
    if result.type == "scam":
        verdict = await asyncio.to_thread(
            scam.analyze, msg.text, msg.redaction_flags, msg.language)
        reply = f"{M.READ_PREFIX}\n{msg.text}\n\n{M.scam_reply(verdict, msg.language)}"
    else:
        reply = f"{M.READ_PREFIX}\n{msg.text}\n\n{M.routed_line(result.type, result.reason)}"

    try:
        await status.edit_text(reply)
    except Exception:
        # Editing can fail (e.g. message too old); send a fresh reply instead.
        log.warning("could not edit 'Checking…' message; sending a new reply", exc_info=True)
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
        try:
            if update.effective_user:
                store.save_consent(update.effective_user.id)
        except Exception:
            log.warning("could not save consent to the database", exc_info=True)
        await update.message.reply_text(M.AGREED)


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/help -> list what the user can send (asks for consent first if needed)."""
    if update.message:
        await update.message.reply_text(M.HELP if _consented(update, context) else M.PLEASE_AGREE)


# --------------------------------------------------------------------------- #
# Message inputs (Phase 2)
# --------------------------------------------------------------------------- #
async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Plain text -> detect language, redact, echo."""
    if not update.message or not update.message.text:
        return
    if not _consented(update, context):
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
        log.exception("text handler failed")
        await update.message.reply_text(M.ERROR)


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Photo -> download -> OCR -> detect language -> redact -> echo."""
    if not update.message or not update.message.photo:
        return
    if not _consented(update, context):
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
        log.exception("photo handler failed")
        await update.message.reply_text(M.ERROR)


async def on_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Voice note -> download .ogg -> transcribe -> redact -> echo."""
    voice = update.message.voice if update.message else None
    if not voice:
        return
    if not _consented(update, context):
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
        log.exception("voice handler failed")
        await update.message.reply_text(M.ERROR)


def register(app: Application) -> None:
    """Attach all handlers to the application."""
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("agree", agree))
    app.add_handler(CommandHandler("help", help_cmd))
    # Non-command text:
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.VOICE, on_voice))

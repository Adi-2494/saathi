"""Telegram command/message handlers.

Phase 1: /start (consent) and /agree.
Phase 2: text, photo and voice handlers that turn any input into ONE Message and
echo back "I read: ...".
Phase 4: scam helper. Phase 5: bill helper + "Paid / Remind later" buttons.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from pathlib import Path

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from ..core import config, redact, store
from ..helpers import bill, chat, scam
from ..router import router
from ..scheduler import reminders
from ..understand import language, ocr, speech
from ..understand.message import Message
from . import messages_hi_en as M

# Errors are still answered politely, but the real cause is printed in the
# terminal so we can fix it (a silent "couldn't read that" hides the bug).
log = logging.getLogger(__name__)

# Long OCR text is cut in the "I read" echo so replies stay readable (and
# under Telegram's 4096-character limit).
_ECHO_MAX = 400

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


async def _echo_message(update: Update, context: ContextTypes.DEFAULT_TYPE,
                        msg: Message) -> None:
    """Understand -> route -> store -> helper or chat reply."""
    if not msg.text:
        await update.message.reply_text(M.COULD_NOT_READ)
        return

    # Claude can take several seconds: tell the user right away that we're on it,
    # then replace this message with the answer.
    status = await update.message.reply_text(M.CHECKING)

    # Short conversation memory, so "why?" / "what should I do now?" make sense,
    # plus the last item checked, so "it's a bill" / "analyse it" can re-check it.
    history = context.user_data.setdefault("history", [])
    last_bot = next((t["text"] for t in reversed(history) if t["role"] == "bot"), "")
    last_item = context.user_data.get("last_item")
    prev_text = last_item.text[:300] if last_item else ""

    # Route the message (rules first, Claude for unclear cases). Claude runs as a
    # blocking subprocess, so run it in a thread to keep the bot responsive.
    result = await asyncio.to_thread(router.route, msg, last_bot, prev_text)

    # Store the redacted message + routing result (never crash on DB errors).
    try:
        user_id = update.effective_user.id if update.effective_user else None
        store.save_routed(msg, result, user_id=user_id)
    except Exception:
        log.warning("could not store routed message", exc_info=True)

    # A correction / "analyse it": re-check the PREVIOUS item as the given type.
    target = msg
    if result.about_previous and last_item is not None:
        target = last_item
    elif result.type != "chat":
        context.user_data["last_item"] = msg

    body, keyboard, summary = await _dispatch(update, msg, target, result, history)
    if target is not msg:
        body = f"{M.RECHECKED}\n\n{body}"
        summary = f"Re-checked the previous item as {result.type}. {summary}"

    # Show what we HEARD only for voice notes, so the user can confirm it. Typed
    # text is already known, and raw OCR of a photo is messy and confusing.
    if target.input_type == "voice" and result.type != "chat":
        echo = target.text if len(target.text) <= _ECHO_MAX else target.text[:_ECHO_MAX] + "…"
        reply = f"{M.READ_PREFIX}\n{echo}\n\n{body}"
    else:
        reply = body

    history.append({"role": "user", "text": msg.text[:300]})
    history.append({"role": "bot", "text": summary[:400]})
    del history[:-chat.HISTORY_TURNS * 2]  # keep memory small

    try:
        await status.edit_text(reply, reply_markup=keyboard)
    except Exception:
        # Editing can fail (e.g. message too old); send a fresh reply instead.
        log.warning("could not edit 'One moment…' message; sending a new reply", exc_info=True)
        await update.message.reply_text(reply, reply_markup=keyboard)


async def _dispatch(update: Update, msg: Message, target: Message, result, history):
    """Run the helper for `result.type` on `target`. Returns (body, buttons, summary)."""
    keyboard = None
    if result.type == "chat" and result.source == "rule":
        # "hi" / "thanks" / "ok": instant fixed reply, no Claude call.
        body = M.SIMPLE_CHAT[router.simple_chat_kind(msg.text)]
        summary = body
    elif result.type == "chat":
        answer = await asyncio.to_thread(chat.reply, msg.text, msg.language, history)
        body = answer or M.CHAT_FALLBACK
        summary = body
    elif result.type == "scam":
        verdict = await asyncio.to_thread(
            scam.analyze, target.text, target.redaction_flags, target.language)
        body = M.scam_reply(verdict, target.language)
        summary = (f"Checked a message for scams: {verdict.risk} risk"
                   f" ({verdict.scam_type}). Reasons: {'; '.join(verdict.reasons[:3])}")
    elif result.type == "bill_or_letter":
        body, keyboard, b = await _handle_bill(update, target)
        summary = (f"Read a {b.doc_type}: amount {b.amount}, due date {b.due_date}"
                   + (" (already paid)" if b.doc_type == "receipt" else ""))
    else:
        body = M.routed_line(result.type, result.reason)
        summary = f"Looked at a message: it seems {result.type} ({result.reason})"
    return body, keyboard, summary


async def _handle_bill(update: Update, msg: Message):
    """Read the bill, save it, plan reminders. Returns (reply text, buttons or None, result)."""
    result = await asyncio.to_thread(bill.analyze, msg.text, msg.language)
    today = reminders.now_local().date()
    times, keyboard = [], None
    # Only unpaid bills with a future (or today's) due date get saved + reminders.
    if result.doc_type != "receipt" and result.due_date and result.due_date >= today:
        try:
            user_id = update.effective_user.id if update.effective_user else None
            bill_id = store.save_bill(user_id, update.effective_chat.id, result.doc_type,
                                      result.amount, result.due_date.isoformat(),
                                      result.action_needed)
            times = reminders.schedule_bill(bill_id, update.effective_chat.id, result.due_date)
            keyboard = reminders.bill_keyboard(bill_id)
        except Exception:
            log.exception("could not save bill / reminders")
    return M.bill_reply(result, times, today), keyboard, result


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


async def test_reminder(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/testreminder -> a test bill whose reminder arrives in 1 minute (Checkpoint 5).

    Not listed in /help: it is a developer check, but harmless for anyone.
    """
    if not update.message or not _consented(update, context):
        return
    chat_id = update.effective_chat.id
    today = reminders.now_local().date()
    bill_id = store.save_bill(update.effective_user.id, chat_id, "test", 1.0,
                              today.isoformat(), "test")
    store.add_reminder(bill_id, chat_id, time.time() + 60, "test")
    await update.message.reply_text(M.TEST_REMINDER_SET)


# --------------------------------------------------------------------------- #
# Buttons under bills / reminders (Phase 5)
# --------------------------------------------------------------------------- #
async def on_bill_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles "✅ Paid" and "⏰ Remind later" (callback data: bill:<action>:<id>)."""
    query = update.callback_query
    try:
        _, action, raw_id = query.data.split(":")
        row = store.get_bill(int(raw_id))
        # Only the person the bill belongs to may change it.
        if row is None or row["user_id"] != update.effective_user.id:
            await query.answer(M.BILL_NOT_FOUND, show_alert=True)
            return
        if row["status"] == "paid":
            await query.answer()
            await query.edit_message_reply_markup(None)
            await query.message.reply_text(M.BILL_ALREADY_PAID)
            return
        if action == "paid":
            store.mark_bill_paid(row["id"])
            await query.answer("✅")
            await query.edit_message_reply_markup(None)
            await query.message.reply_text(M.BILL_PAID_OK)
        elif action == "later":
            at = reminders.remind_later_time(reminders.now_local())
            store.add_reminder(row["id"], row["chat_id"], at.timestamp(), "later")
            await query.answer("⏰")
            await query.edit_message_reply_markup(None)
            await query.message.reply_text(M.bill_later_ok(at))
        else:
            await query.answer()
    except Exception:
        log.exception("bill button failed")
        try:
            await query.answer(M.ERROR, show_alert=True)
        except Exception:
            pass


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
            is_forwarded=update.message.forward_origin is not None,
        )
        await _echo_message(update, context, msg)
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
        await _echo_message(update, context, msg)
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
        await _echo_message(update, context, msg)
    except Exception:
        log.exception("voice handler failed")
        await update.message.reply_text(M.ERROR)


def register(app: Application) -> None:
    """Attach all handlers to the application."""
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("agree", agree))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("testreminder", test_reminder))
    app.add_handler(CallbackQueryHandler(on_bill_button, pattern=r"^bill:"))
    # Non-command text:
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.VOICE, on_voice))

    # Check for due bill reminders every 30 seconds (JobQueue = APScheduler).
    app.job_queue.run_repeating(reminders.send_due_reminders, interval=30, first=10)

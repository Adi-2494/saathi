"""Telegram command/message handlers.

Phase 1: /start (consent) and /agree.
Phase 2: text, photo and voice handlers that turn any input into ONE Message and
echo back "I read: ...".
Phase 4: scam helper. Phase 5: bill helper + "Paid / Remind later" buttons.
Phase 6: medicine helper, /addmed /meds /delmed, dose reminders with "Taken",
         prescriptions -> medicines + times (confirmed by the user before saving).
Phase 7: /family /join /unlink /alerts, approval buttons, family alerts.
Phase 8: fact-check helper for news forwards (real fact-checks only, with links).
Learning loop: QR codes in photos, 👍/👎 feedback, missed scams saved for review.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from ..core import config, llm, redact, store
from ..family import alert_policy, linking, notifier
from ..helpers import bill, chat, factcheck, medicine, prescription, scam
from ..router import router
from ..scheduler import medicine_reminders, reminders
from ..understand import language, ocr, qr, speech
from ..understand.message import Message
from . import messages_hi_en as M

# Errors are still answered politely, but the real cause is printed in the
# terminal so we can fix it (a silent "couldn't read that" hides the bug).
log = logging.getLogger(__name__)

def _ai_down() -> str | None:
    """The "AI helper unavailable" message if the last Claude call just failed, else None."""
    kind = llm.unavailable()
    return M.AI_UNAVAILABLE[kind] if kind else None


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


# --- Abuse throttle: cap how fast one user can trigger work (Claude calls, downloads) ---
_rate_hits: dict = {}


def _rate_ok(user_id: int) -> bool:
    """False when this user has exceeded BOT_RATE_MAX messages in BOT_RATE_WINDOW."""
    now = time.time()
    hits = [t for t in _rate_hits.get(user_id, []) if now - t < config.BOT_RATE_WINDOW]
    hits.append(now)
    _rate_hits[user_id] = hits
    return len(hits) <= config.BOT_RATE_MAX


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

    # Safety net: a "medicine" with SEVERAL medicines on it is a prescription; the
    # strip reader would only read the first one.
    if result.type == "medicine" and router.looks_like_prescription(msg.text):
        result.type = "prescription"

    # A photo sent after /addmed is a prescription or a strip, whatever else it looks like.
    if context.user_data.get("addmed") and msg.input_type == "image":
        if result.type != "medicine":
            result.type = "prescription"
        if result.type == "prescription":
            context.user_data.pop("addmed", None)

    # Store the redacted message + routing result (never crash on DB errors).
    # A prescription's text is NOT stored (planner: don't store prescriptions).
    try:
        user_id = update.effective_user.id if update.effective_user else None
        stored = msg
        if result.type == "prescription":
            stored = Message(text="[prescription photo]", input_type=msg.input_type,
                             language=msg.language)
        store.save_routed(stored, result, user_id=user_id)
    except Exception:
        log.warning("could not store routed message", exc_info=True)

    # A correction / "analyse it": re-check the PREVIOUS item as the given type.
    target = msg
    if result.about_previous and last_item is not None:
        target = last_item
    elif result.type != "chat":
        context.user_data["last_item"] = msg

    if result.source == "llm" and result.confidence <= 0.3 and _ai_down():
        # Claude couldn't classify it because it's unavailable: don't pretend it's "normal".
        body, keyboard, summary = _ai_down(), None, "AI helper unavailable"
    else:
        body, keyboard, summary = await _dispatch(update, context, msg, target, result, history)
    if target is not msg:
        body = f"{M.RECHECKED}\n\n{body}"
        summary = f"Re-checked the previous item as {result.type}. {summary}"

    # Claude paused (usage limit): this answer came from the small local backup.
    if llm.claude_paused() and not (result.type == "chat" and result.source == "rule"):
        body = f"{body}\n\n{M.BACKUP_NOTE}"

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


async def _dispatch(update: Update, context: ContextTypes.DEFAULT_TYPE, msg: Message,
                    target: Message, result, history):
    """Run the helper for `result.type` on `target`. Returns (body, buttons, summary)."""
    keyboard = None
    if result.type == "chat" and result.source == "rule":
        # "hi" / "thanks" / "ok": instant fixed reply, no Claude call.
        body = M.SIMPLE_CHAT[router.simple_chat_kind(msg.text)]
        summary = body
    elif result.type == "chat":
        answer = await asyncio.to_thread(chat.reply, msg.text, msg.language, history)
        body = answer or _ai_down() or M.CHAT_FALLBACK
        summary = body
    elif result.type == "scam":
        verdict = await asyncio.to_thread(
            scam.analyze, target.text, target.redaction_flags, target.language)
        body = M.scam_reply(verdict, target.language)
        summary = (f"Checked a message for scams: {verdict.risk} risk"
                   f" ({verdict.scam_type}). Reasons: {'; '.join(verdict.reasons[:3])}")
        # Alert policy v1: maybe tell the family (always logged, alert or not).
        try:
            if await notifier.scam_checked(context.bot, update.effective_user.id, verdict):
                body += f"\n\n{M.FAMILY_INFORMED}"
        except Exception:
            log.exception("family scam alert failed")
        lesson = {"kind": "scam", "text": target.text, "bot_risk": verdict.risk,
                  "rule_risk": verdict.rule_risk, "llm_risk": verdict.llm_risk,
                  "scam_type": verdict.scam_type,
                  "details": {"signals": verdict.signals, "reasons": verdict.reasons}}
        # Learning loop: Claude saw a clear scam that the rules missed -> a new trick?
        if verdict.llm_risk == "high" and verdict.rule_risk in ("none", "low"):
            _save_lesson(update.effective_user.id, lesson, "rules_missed")
        keyboard = _feedback_keyboard(context, lesson)
    elif result.type == "fake_news":
        fc = await asyncio.to_thread(
            factcheck.check, target.text, target.redaction_flags, target.language)
        body = M.factcheck_reply(fc, target.language)
        if fc.status == "match":
            summary = (f"Fact-checked a forward: {fc.match.verdict} according to "
                       f"{fc.match.publisher} ({fc.match.url})")
        else:
            summary = f"Fact-checked a forward: couldn't verify it ({fc.reason})"
        log.info("fact-check: %s — %s", fc.status, fc.reason)
        try:
            if await notifier.fake_news_checked(context.bot, update.effective_user.id, fc):
                body += f"\n\n{M.FAMILY_INFORMED}"
        except Exception:
            log.exception("family fake-news alert failed")
        keyboard = _feedback_keyboard(context, {
            "kind": "fake_news", "text": target.text,
            "bot_risk": fc.match.verdict if fc.status == "match" else "unverifiable",
            "details": {"url": fc.match.url if fc.match else None, "reason": fc.reason}})
    elif result.type == "bill_or_letter":
        body, keyboard, b = await _handle_bill(update, target)
        summary = (f"Read a {b.doc_type}: amount {b.amount}, due date {b.due_date}"
                   + (" (already paid)" if b.doc_type == "receipt" else ""))
        if not b.amount and not b.due_date:
            # Nothing to pay and no date: don't call it a bill ("order delivered today").
            body, keyboard = M.routed_line("normal", "no amount or due date"), None
            summary = "Looked at a message: no amount or due date, not a bill"
    elif result.type == "prescription":
        body, keyboard, summary = await _handle_prescription(context, target)
    elif result.type == "medicine" and context.user_data.get("addmed"):
        # Strip photo while adding a medicine: use the label's name, then ask the times.
        label = await asyncio.to_thread(medicine.read_label, target.text)
        name = " ".join(x for x in (label.brand_name or label.generic_name, label.strength) if x)
        if name:
            context.user_data["addmed"] = {"step": "times", "name": name[:60], "at": time.time()}
            body = M.addmed_ask_times(name[:60])
        else:
            body = _ai_down() or M.MED_UNREADABLE
        summary = f"Asked for the times of {name or 'an unreadable strip'}"
    elif result.type == "medicine":
        body, summary = await _handle_medicine(update, target)
    else:
        body = M.routed_line(result.type, result.reason)
        summary = f"Looked at a message: it seems {result.type} ({result.reason})"
    return body, keyboard, summary


# --------------------------------------------------------------------------- #
# Learning loop: 👍 / 👎 under scam and fact-check answers
# --------------------------------------------------------------------------- #
_FB_KEEP = 20          # remember the last 20 answers per user for their buttons


def _save_lesson(user_id: int, lesson: dict, source: str) -> None:
    """Store a REDACTED copy for human review (scripts/review_scam_lessons.py)."""
    try:
        store.add_lesson(user_id, lesson["kind"], source, lesson["text"],
                         lesson.get("bot_risk", ""), lesson.get("rule_risk", ""),
                         lesson.get("llm_risk", ""), lesson.get("scam_type", ""),
                         json.dumps(lesson.get("details", {}), ensure_ascii=False, default=str),
                         status="confirmed" if source == "feedback_right" else "pending")
    except Exception:
        log.exception("could not save a scam lesson")


def _feedback_keyboard(context: ContextTypes.DEFAULT_TYPE, lesson: dict) -> InlineKeyboardMarkup:
    """👍/👎 buttons. The answer is kept in memory only until a button is tapped."""
    fb = context.user_data.setdefault("feedback", {})
    token = os.urandom(4).hex()
    fb[token] = lesson
    for old in list(fb)[:-_FB_KEEP]:
        fb.pop(old, None)
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(M.BTN_FB_UP, callback_data=f"fb:{token}:up"),
        InlineKeyboardButton(M.BTN_FB_DOWN, callback_data=f"fb:{token}:down"),
    ]])


async def on_feedback_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    try:
        _, token, vote = q.data.split(":")
    except ValueError:
        return
    lesson = context.user_data.get("feedback", {}).pop(token, None)
    try:
        await q.edit_message_reply_markup(reply_markup=None)   # one vote per answer
    except Exception:
        pass
    if lesson is None:
        await q.message.reply_text(M.FB_EXPIRED)
        return
    _save_lesson(update.effective_user.id, lesson,
                 "feedback_right" if vote == "up" else "feedback_wrong")
    await q.message.reply_text(M.FB_THANKS_UP if vote == "up" else M.FB_THANKS_DOWN)


# A prescription list waits this long for ✅ Save / corrections.
_RX_TIMEOUT = 30 * 60


def _rx_keyboard(context: ContextTypes.DEFAULT_TYPE) -> InlineKeyboardMarkup:
    """Save / Cancel buttons. A fresh token each time, so an OLD message's button
    can't save a list that has since been corrected."""
    token = str(time.time_ns())
    context.user_data["pending_rx"]["token"] = token
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(M.BTN_RX_SAVE, callback_data=f"rx:save:{token}"),
        InlineKeyboardButton(M.BTN_RX_CANCEL, callback_data=f"rx:cancel:{token}"),
    ]])


async def _handle_prescription(context: ContextTypes.DEFAULT_TYPE, msg: Message):
    """Read medicines + times from a prescription; ask the user to confirm before saving."""
    today = reminders.now_local().date()
    result = None
    if msg.input_type == "image" and msg.file_path:
        # Handwriting: the stronger model reads the masked PHOTO directly.
        masked = await asyncio.to_thread(ocr.masked_copy, msg.file_path)
        result = await asyncio.to_thread(prescription.read_image, masked, today)
    if not result or not result.medicines:
        result = await asyncio.to_thread(prescription.read, msg.text, today)
    if not result.medicines:
        return ((_ai_down() or M.RX_NOTHING) + "\n\n" + M.MED_DOCTOR, None,
                "Could not read the prescription")
    context.user_data["pending_rx"] = {"meds": result.medicines, "at": time.time()}
    names = ", ".join(m.name for m in result.medicines)
    return (M.rx_confirm(result.medicines), _rx_keyboard(context),
            f"Read a prescription: {names}; waiting for the user to check and save")


async def _continue_rx(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """If a prescription list is waiting for Save, treat this text as a possible
    correction. True if handled (corrected, or politely refused)."""
    pending = context.user_data.get("pending_rx")
    # "hi" / "thanks" are never corrections: answer them instantly as usual.
    if not pending or router.is_simple_chat(update.message.text or ""):
        return False
    if time.time() - pending["at"] > _RX_TIMEOUT:
        context.user_data.pop("pending_rx", None)
        return False
    status = await update.message.reply_text(M.CHECKING)
    clean, _ = redact.redact(update.message.text or "")
    edit = await asyncio.to_thread(prescription.apply_edit, pending["meds"], clean,
                                   reminders.now_local().date())
    if edit.kind == "not_an_edit":
        await status.delete()
        return False
    pending["at"] = time.time()
    if edit.kind == "applied":
        await status.edit_text(M.rx_updated(pending["meds"], edit), reply_markup=_rx_keyboard(context))
    elif edit.kind == "refused":
        await status.edit_text(M.rx_refused(edit.reply))
    else:
        # Nothing to change: show Claude's explanation if it gave one.
        await status.edit_text(f"🤔 {edit.reply}\n\n{M.RX_EDIT_UNCLEAR}" if edit.reply
                               else M.RX_EDIT_UNCLEAR)
    return True


async def on_rx_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles "✅ Save" / "❌ Cancel" under a prescription (callback rx:<action>:<token>)."""
    query = update.callback_query
    try:
        _, action, token = query.data.split(":")
        pending = context.user_data.get("pending_rx")
        await query.answer()
        await query.edit_message_reply_markup(None)
        if not pending or pending.get("token") != token:
            await query.message.reply_text(M.RX_EXPIRED)
            return
        context.user_data.pop("pending_rx", None)
        if action != "save":
            await query.message.reply_text(M.RX_CANCELLED)
            return
        saved = []
        for m in pending["meds"]:
            if m.times and not m.as_needed:
                store.add_medicine(update.effective_user.id, update.effective_chat.id,
                                   m.name, m.times, end_date=m.end_date)
                saved.append(m.name)
        await query.message.reply_text(M.rx_saved(saved) if saved else M.RX_NOTHING)
    except Exception:
        log.exception("prescription button failed")
        try:
            await query.message.reply_text(M.ERROR)
        except Exception:
            pass


async def _handle_medicine(update: Update, msg: Message):
    """Read the strip label and match it to the user's list. Returns (reply, summary)."""
    result = await asyncio.to_thread(medicine.read_label, msg.text)
    if not (result.brand_name or result.generic_name):
        return ((_ai_down() or M.MED_UNREADABLE) + "\n\n" + M.MED_DOCTOR,
                "Could not read the medicine name")
    meds = store.list_medicines(update.effective_user.id) if update.effective_user else []
    match, strength_differs = medicine.match_schedule(result, meds)
    summary = (f"Read a medicine label: {result.brand_name or result.generic_name} "
               f"{result.strength}; " + (f"in the user's list as {match['name']}" if match
                                          else "NOT in the user's list"))
    return M.med_reply(result, match, strength_differs), summary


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
# Medicines (Phase 6)
# --------------------------------------------------------------------------- #
# Guided /addmed: the next text answers the bot's question. The flow expires,
# so an unrelated message much later isn't taken as a medicine name.
_ADDMED_TIMEOUT = 10 * 60


async def addmed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/addmed — add a medicine with the doctor-given times, step by step.

    Also works in one go: /addmed Dolo 650 9am 9pm
    """
    if not update.message:
        return
    if not _consented(update, context):
        await update.message.reply_text(M.PLEASE_AGREE)
        return
    name, times = medicine.parse_addmed(" ".join(context.args or []))
    await _addmed_step(update, context, name, times)


async def _addmed_step(update: Update, context: ContextTypes.DEFAULT_TYPE,
                       name: str, times: list) -> None:
    """Save when we have both name and times; otherwise ask for what's missing."""
    if name and times:
        context.user_data.pop("addmed", None)
        store.add_medicine(update.effective_user.id, update.effective_chat.id, name[:60], times)
        await update.message.reply_text(M.med_added(name[:60], times))
    elif name:
        context.user_data["addmed"] = {"step": "times", "name": name[:60], "at": time.time()}
        await update.message.reply_text(M.addmed_ask_times(name[:60]))
    else:
        context.user_data["addmed"] = {"step": "name", "at": time.time()}
        await update.message.reply_text(M.ADDMED_ASK_NAME)


async def _continue_addmed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """If an /addmed conversation is open, treat this text as the answer. True if handled."""
    flow = context.user_data.get("addmed")
    if not flow:
        return False
    if time.time() - flow["at"] > _ADDMED_TIMEOUT:
        context.user_data.pop("addmed", None)
        return False
    text = update.message.text or ""
    name, times = medicine.parse_addmed(text)
    if flow["step"] == "name":
        # The name may already include the times ("Dolo 650 subah 9 raat 9").
        await _addmed_step(update, context, name, times)
    elif times:
        await _addmed_step(update, context, flow["name"], times)
    else:
        flow["at"] = time.time()
        await update.message.reply_text(M.ADDMED_TIMES_AGAIN)
    return True


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/cancel — stop a guided flow (e.g. /addmed)."""
    if update.message:
        had_flow = context.user_data.pop("addmed", None) is not None
        await update.message.reply_text(M.ADDMED_CANCELLED if had_flow else M.NOTHING_TO_CANCEL)


# Mistyped / guessed commands that mean an existing one.
_COMMAND_ALIASES = {
    "med": "meds", "medicine": "meds", "medicines": "meds", "dawai": "meds", "dawa": "meds",
    "list": "meds", "add": "addmed", "addmedicine": "addmed", "adddawai": "addmed",
    "stop": "cancel", "parivar": "family", "families": "family",
}


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Any command we don't have: follow an alias, or explain what exists."""
    if not update.message or not update.message.text:
        return
    word = update.message.text.split()[0].lstrip("/").split("@")[0].lower()
    context.args = update.message.text.split()[1:]
    target = {"meds": meds, "addmed": addmed, "cancel": cancel,
              "family": family}.get(_COMMAND_ALIASES.get(word, ""))
    if target:
        await target(update, context)
    else:
        await update.message.reply_text(M.UNKNOWN_COMMAND)


async def meds(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/meds — list the user's medicines and times."""
    if not update.message or not _consented(update, context):
        return
    rows = store.list_medicines(update.effective_user.id)
    await update.message.reply_text(M.meds_list(rows) if rows else M.MEDS_EMPTY)


async def delmed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/delmed <number from /meds> — remove a medicine from the list."""
    if not update.message or not _consented(update, context):
        return
    rows = store.list_medicines(update.effective_user.id)
    try:
        row = rows[int((context.args or [""])[0]) - 1]
    except (ValueError, IndexError):
        await update.message.reply_text(M.meds_list(rows) if rows else M.MEDS_EMPTY)
        return
    store.deactivate_medicine(row["id"], update.effective_user.id)
    await update.message.reply_text(f"🗑️ हटा दिया / Removed: {row['name']}")


async def test_dose(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/testdose — a test dose in 1 minute, "missed" 2 minutes later (Checkpoint 6)."""
    if not update.message or not _consented(update, context):
        return
    uid, chat_id = update.effective_user.id, update.effective_chat.id
    # Inactive, so it never gets daily doses; only this one test dose.
    med_id = store.add_medicine(uid, chat_id, "Test medicine (test)", [], active=False)
    store.ensure_dose(med_id, uid, chat_id, time.time() + 60, miss_after=120)
    await update.message.reply_text(M.TEST_DOSE_SET)


async def on_dose_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles "✅ Taken" (callback data: dose:taken:<id>)."""
    query = update.callback_query
    try:
        row = store.get_dose(int(query.data.split(":")[2]))
        if row is None or row["user_id"] != update.effective_user.id:
            await query.answer(M.DOSE_NOT_FOUND, show_alert=True)
            return
        await query.answer("✅")
        await query.edit_message_reply_markup(None)
        if row["status"] in ("taken", "taken_late"):
            await query.message.reply_text(M.DOSE_ALREADY)
            return
        # Tapped after the window -> "taken_late" (keeps the missed-dose data honest).
        status = "taken" if row["status"] == "pending" else "taken_late"
        store.set_dose(row["id"], status=status, taken_at=time.time())
        await query.message.reply_text(M.DOSE_TAKEN_OK)
    except Exception:
        log.exception("dose button failed")
        try:
            await query.answer(M.ERROR, show_alert=True)
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Family linking (Phase 7)
# --------------------------------------------------------------------------- #
def _name(update: Update) -> str:
    u = update.effective_user
    return (u.full_name or u.first_name or "Family member") if u else "Family member"


async def family(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/family — your family code (made on first use; '/family code' for a new one)
    and who is linked."""
    if not update.message:
        return
    if not _consented(update, context):
        await update.message.reply_text(M.PLEASE_AGREE)
        return
    uid = update.effective_user.id
    fam = store.get_family(uid)
    wants_code = bool(context.args) and context.args[0].lower() in ("code", "new", "naya")
    if fam is None or wants_code or (fam["code_expires"] or 0) < time.time():
        code = linking.new_code(uid, update.effective_chat.id, update.effective_user.first_name or "")
        await update.message.reply_text(M.family_code(code))
        fam = store.get_family(uid)
    await update.message.reply_text(M.family_overview(
        fam, store.links_of_elder(uid), store.links_of_member(uid),
        store.links_of_elder(uid, status="pending")))


async def join(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/join <code> [what you call them] — ask to get alerts about a family member."""
    if not update.message:
        return
    if not context.args:
        await update.message.reply_text(M.JOIN_USAGE)
        return
    code, label = context.args[0], " ".join(context.args[1:])
    status, fam, link_id = linking.join(code, update.effective_user.id, update.effective_chat.id,
                                        _name(update), label)
    if status != "ok":
        await update.message.reply_text({
            "bad_code": M.JOIN_BAD_CODE, "too_many_tries": M.JOIN_TOO_MANY,
            "own_code": M.JOIN_OWN_CODE, "already_linked": M.JOIN_ALREADY}[status])
        return
    # Consent: the elderly user must approve before anything is shared.
    await context.bot.send_message(
        fam["elder_chat_id"], M.link_request(_name(update)),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(M.BTN_ALLOW, callback_data=f"fam:allow:{link_id}"),
            InlineKeyboardButton(M.BTN_DENY, callback_data=f"fam:deny:{link_id}")]]))
    await update.message.reply_text(M.JOIN_WAITING)


async def on_family_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """"✅ Allow" / "❌ Don't allow" on a link request (callback fam:<action>:<link id>)."""
    query = update.callback_query
    try:
        _, action, raw_id = query.data.split(":")
        link = store.get_link(int(raw_id))
        # Only the elderly user the request is about can answer it.
        if link is None or link["elder_user_id"] != update.effective_user.id:
            await query.answer(M.LINK_GONE, show_alert=True)
            return
        await query.answer()
        await query.edit_message_reply_markup(None)
        if action == "allow":
            store.set_link_status(link["id"], "approved")
            await query.message.reply_text(M.link_approved_elder(link["member_name"]))
            await context.bot.send_message(link["member_chat_id"],
                                           M.link_approved_member(link["elder_label"] or M.FAMILY_DEFAULT_LABEL))
        else:
            store.set_link_status(link["id"], "rejected")
            await query.message.reply_text(M.LINK_DENIED_ELDER)
            await context.bot.send_message(link["member_chat_id"], M.LINK_DENIED_MEMBER)
    except Exception:
        log.exception("family button failed")
        try:
            await query.answer(M.ERROR, show_alert=True)
        except Exception:
            pass


async def unlink(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/unlink <number from /family> — stop a link (either side can)."""
    if not update.message:
        return
    uid = update.effective_user.id
    links = store.links_of_elder(uid) + store.links_of_member(uid)
    try:
        link = links[int((context.args or [""])[0]) - 1]
    except (ValueError, IndexError):
        await update.message.reply_text(M.family_overview(
            store.get_family(uid), store.links_of_elder(uid), store.links_of_member(uid), []))
        return
    store.set_link_status(link["id"], "removed")
    who = link["member_name"] if link["elder_user_id"] == uid else link["elder_label"]
    await update.message.reply_text(f"🗑️ हटा दिया / Removed: {who}")


async def alerts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/alerts [setting value] — show or change this family's alert policy."""
    if not update.message:
        return
    fam = store.get_family(update.effective_user.id)
    if fam is None:
        await update.message.reply_text(M.ALERTS_ONLY_ELDER)
        return
    settings = alert_policy.settings_from_json(fam["settings"])
    if len(context.args or []) == 2:
        key, raw = context.args[0].lower(), context.args[1].lower()
        kind = alert_policy.EDITABLE.get(key)
        try:
            if kind is bool:
                if raw not in ("on", "off"):
                    raise ValueError
                settings[key] = raw == "on"
            elif kind in (int, float):
                value = kind(raw)
                if not (0 <= value <= (1 if kind is float else 30)):
                    raise ValueError
                settings[key] = value
            else:
                raise ValueError
            store.set_family_settings(fam["elder_user_id"], json.dumps(settings))
        except ValueError:
            await update.message.reply_text(M.ALERTS_BAD + M.alerts_settings(settings))
            return
    await update.message.reply_text(M.alerts_settings(settings))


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
    if not _rate_ok(update.effective_user.id):
        await update.message.reply_text(M.RATE_LIMITED)
        return
    try:
        # Answering an /addmed question ("Which medicine?" / "At what times?")
        if await _continue_addmed(update, context):
            return
        # Correcting a prescription list that is waiting for ✅ Save
        if await _continue_rx(update, context):
            return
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
    if not _rate_ok(update.effective_user.id):
        await update.message.reply_text(M.RATE_LIMITED)
        return
    try:
        os.makedirs(_INCOMING, exist_ok=True)
        # photo[-1] is the highest-resolution version Telegram sent.
        tg_file = await update.message.photo[-1].get_file()
        dest = str(_INCOMING / f"{tg_file.file_unique_id}.jpg")
        await tg_file.download_to_drive(dest)

        raw = ocr.image_to_text(dest)
        lang = language.detect(raw)
        # A QR code ("scan to receive money") is added as a plain-text line.
        qr_text, qr_flags = qr.describe(dest)
        if qr_text:
            raw = f"{raw}\n{qr_text}".strip()
        clean, flags = redact.redact(raw)
        flags.update(qr_flags)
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
    if not _rate_ok(update.effective_user.id):
        await update.message.reply_text(M.RATE_LIMITED)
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
    app.add_handler(CommandHandler("addmed", addmed))
    app.add_handler(CommandHandler("meds", meds))
    app.add_handler(CommandHandler("delmed", delmed))
    app.add_handler(CommandHandler("testdose", test_dose))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(on_dose_button, pattern=r"^dose:"))
    app.add_handler(CallbackQueryHandler(on_rx_button, pattern=r"^rx:"))
    app.add_handler(CommandHandler("family", family))
    app.add_handler(CommandHandler("join", join))
    app.add_handler(CommandHandler("unlink", unlink))
    app.add_handler(CommandHandler("alerts", alerts))
    app.add_handler(CallbackQueryHandler(on_family_button, pattern=r"^fam:"))
    app.add_handler(CallbackQueryHandler(on_feedback_button, pattern=r"^fb:"))
    # Non-command text:
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.VOICE, on_voice))
    # Any other /command (registered LAST so real commands win): aliases or help.
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    # Check for due bill reminders every 30 seconds (JobQueue = APScheduler).
    app.job_queue.run_repeating(reminders.send_due_reminders, interval=30, first=10)
    # Medicine doses: create today's doses, send due ones, record missed ones.
    app.job_queue.run_repeating(medicine_reminders.run_dose_checks, interval=30, first=15)
    # Family alert for unpaid bills due soon (checked every 10 minutes).
    app.job_queue.run_repeating(reminders.check_bills_for_family, interval=600, first=60)

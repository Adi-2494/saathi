"""Medicine dose reminders + missed-dose tracking (Phase 6).

Every 30 seconds (JobQueue):
  1. make sure today's dose rows exist for every active medicine,
  2. send each dose whose time has come, with a "✅ Taken" button,
  3. a dose with no ✅ within DOSE_MISS_MINUTES becomes:
       missed   — the reminder WAS sent (Phase 7 will alert the family), or
       not_sent — the bot was off at that time, so it isn't the user's fault.
Doses live in SQLite, so restarts don't lose them and the dashboard can read them.
"""
from __future__ import annotations

import logging
import time
from datetime import date, datetime, time as dtime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest, Forbidden
from telegram.ext import ContextTypes

from ..bot import messages_hi_en as M
from ..core import config, store
from ..family import notifier
from .reminders import TZ, now_local

log = logging.getLogger(__name__)


def dose_times(times_csv: str, day: date) -> list:
    """'08:00,20:00' + a day -> the two datetimes (local time)."""
    out = []
    for t in (times_csv or "").split(","):
        try:
            h, m = (int(x) for x in t.strip().split(":"))
            out.append(datetime.combine(day, dtime(h, m), TZ))
        except ValueError:
            continue
    return out


def ensure_today_doses(now: datetime) -> None:
    """Create today's dose rows. Times before the medicine was added are skipped
    (adding a 08:00 medicine at 9 PM must not create a 'missed' 08:00 dose)."""
    miss_after = config.DOSE_MISS_MINUTES * 60
    for med in store.list_medicines():
        # A course ("x 5 days") stops after its last day.
        if med["end_date"] and now.date().isoformat() > med["end_date"]:
            continue
        for at in dose_times(med["times"], now.date()):
            if at.timestamp() >= med["created_at"] - 60:
                store.ensure_dose(med["id"], med["user_id"], med["chat_id"],
                                  at.timestamp(), miss_after)


def dose_keyboard(dose_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(M.BTN_TAKEN, callback_data=f"dose:taken:{dose_id}")]])


async def run_dose_checks(context: ContextTypes.DEFAULT_TYPE) -> None:
    """JobQueue callback: create, send and close doses."""
    try:
        ensure_today_doses(now_local())
        now = time.time()
        for d in store.doses_to_send(now):
            at = datetime.fromtimestamp(d["scheduled_at"], TZ)
            if await _send(context, d["chat_id"], M.dose_reminder(d["name"], at), d["id"]):
                store.set_dose(d["id"], sent=True)
        for d in store.doses_overdue(now):
            at = datetime.fromtimestamp(d["scheduled_at"], TZ)
            if d["sent"]:
                store.set_dose(d["id"], status="missed")
                log.info("dose %s missed (%s)", d["id"], d["name"])
                await _send(context, d["chat_id"], M.dose_missed(d["name"], at), d["id"])
                # Alert policy v1: a missed dose -> tell the family.
                await notifier.dose_missed(context.bot, d["user_id"], d["id"], d["name"], at)
            else:
                store.set_dose(d["id"], status="not_sent")
    except Exception:
        log.exception("dose check failed")


async def _send(context, chat_id: int, text: str, dose_id: int) -> bool:
    """Send a dose message with the ✅ button. True if delivered (or never deliverable)."""
    try:
        await context.bot.send_message(chat_id, text, reply_markup=dose_keyboard(dose_id))
        return True
    except (Forbidden, BadRequest):
        log.warning("dose %s message could not be delivered", dose_id)
        return True
    except Exception:
        log.exception("dose %s message failed; will retry", dose_id)
        return False


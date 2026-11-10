"""Bill reminders: plan them, store them, and send them when they are due.

How it works:
  * When a bill arrives we PLAN reminders (2 days before + on the due date, at
    REMINDER_HOUR local time) and save them in the SQLite `reminders` table.
  * A job runs every 30 seconds (python-telegram-bot's JobQueue, which uses
    APScheduler) and sends every reminder whose time has come.
Keeping reminders in our own table (not only in the scheduler's memory) means
they survive bot restarts, and the dashboard / family alerts can read them.
"""
from __future__ import annotations

import logging
import time
from datetime import date, datetime, time as dtime, timedelta
from typing import List, Tuple
from zoneinfo import ZoneInfo

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest, Forbidden
from telegram.ext import ContextTypes

from ..bot import messages_hi_en as M
from ..core import config, store
from ..family import notifier

log = logging.getLogger(__name__)

TZ = ZoneInfo(config.TIMEZONE)

# Quiet hours: never send a "remind later" at night.
_DAY_START, _DAY_END = 8, 21


def now_local() -> datetime:
    return datetime.now(TZ)


def plan_reminders(due: date, now: datetime, hour: int = config.REMINDER_HOUR
                   ) -> List[Tuple[datetime, str]]:
    """Reminder times for a due date: 2 days before and on the day, only future ones."""
    plan = [
        (datetime.combine(due - timedelta(days=2), dtime(hour), TZ), "before"),
        (datetime.combine(due, dtime(hour), TZ), "due"),
    ]
    return [(at, kind) for at, kind in plan if at > now]


def remind_later_time(now: datetime, hours: int = config.REMIND_LATER_HOURS) -> datetime:
    """Now + a few hours, moved to the next morning if that lands at night."""
    at = now + timedelta(hours=hours)
    if at.hour >= _DAY_END or at.hour < _DAY_START:
        day = at.date() if at.hour < _DAY_START else at.date() + timedelta(days=1)
        at = datetime.combine(day, dtime(_DAY_START + 1), TZ)  # 9 AM
    return at


def schedule_bill(bill_id: int, chat_id: int, due: date) -> List[datetime]:
    """Save the planned reminders for a bill. Returns their times (for the reply)."""
    planned = plan_reminders(due, now_local())
    for at, kind in planned:
        store.add_reminder(bill_id, chat_id, at.timestamp(), kind)
    return [at for at, _ in planned]


def bill_keyboard(bill_id: int) -> InlineKeyboardMarkup:
    """The "✅ Paid" / "⏰ Remind later" buttons under a bill or reminder."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(M.BTN_PAID, callback_data=f"bill:paid:{bill_id}"),
        InlineKeyboardButton(M.BTN_LATER, callback_data=f"bill:later:{bill_id}"),
    ]])


async def send_due_reminders(context: ContextTypes.DEFAULT_TYPE) -> None:
    """JobQueue callback: send every reminder whose time has come."""
    try:
        rows = store.due_reminders(time.time())
    except Exception:
        log.exception("could not read due reminders")
        return
    for row in rows:
        due = date.fromisoformat(row["due_date"]) if row["due_date"] else None
        text = M.bill_reminder(row["doc_type"], row["amount"], due, now_local().date())
        try:
            await context.bot.send_message(row["chat_id"], text,
                                           reply_markup=bill_keyboard(row["id"]))
        except (Forbidden, BadRequest):
            # The user blocked the bot / chat is gone: retrying won't help.
            log.warning("reminder %s could not be delivered; dropping it", row["reminder_id"])
        except Exception:
            # Network trouble: leave it unsent so the next run retries.
            log.exception("reminder %s failed; will retry", row["reminder_id"])
            continue
        store.mark_reminder_sent(row["reminder_id"])


async def check_bills_for_family(context: ContextTypes.DEFAULT_TYPE) -> None:
    """JobQueue callback: unpaid bills due within the family's window -> alert once.

    Runs only from 2 hours after the reminder hour, so the user first gets their
    own reminder (and a chance to tap "Paid") before the family is involved.
    """
    now = now_local()
    if now.hour < config.REMINDER_HOUR + 2:
        return
    try:
        # 30 days ahead covers any family's bill_due_days; the policy decides.
        last_day = (now.date() + timedelta(days=30)).isoformat()
        for bill in store.unpaid_bills_due_by(last_day):
            days_left = (date.fromisoformat(bill["due_date"]) - now.date()).days
            if days_left < 0 or store.alert_logged("bill_due", bill["id"]):
                continue
            settings = notifier.settings_for(bill["user_id"])
            if days_left <= int(settings["bill_due_days"]):
                await notifier.bill_due(context.bot, bill["user_id"], bill, days_left)
    except Exception:
        log.exception("family bill check failed")

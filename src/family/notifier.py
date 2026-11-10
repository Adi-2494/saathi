"""Send family alerts (Phase 7): ask the policy, LOG the decision, notify members.

Every event goes through `_handle`, which always logs the decision with its
reason (alert or not) — that log is the research data for a learned policy.
Alerts go only to APPROVED family members of that elderly user.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from ..bot import messages_hi_en as M
from ..core import store
from . import alert_policy as policy

log = logging.getLogger(__name__)


async def _handle(bot, elder_user_id: int, kind: str, ref_id: Optional[int],
                  decision: policy.Decision, details: dict, make_text) -> int:
    """Log the decision; if it says alert, send `make_text(label)` to each member.
    Returns how many family members were alerted."""
    members = store.links_of_elder(elder_user_id)
    if decision.alert and not members:
        decision = policy.Decision(False, decision.reason + " — but no family member is linked")
    alert_id = store.log_alert(elder_user_id, kind, ref_id,
                               "alert" if decision.alert else "no_alert",
                               decision.reason, json.dumps(details, default=str))
    if not decision.alert:
        return 0
    sent = 0
    for link in members:
        label = link["elder_label"] or M.FAMILY_DEFAULT_LABEL
        try:
            await bot.send_message(link["member_chat_id"], make_text(label))
            sent += 1
        except Exception:
            log.warning("family alert to member %s failed", link["member_user_id"], exc_info=True)
    store.set_alert_sent(alert_id, sent)
    log.info("family alert (%s): %s -> %d member(s)", kind, decision.reason, sent)
    return sent


def settings_for(elder_user_id: int) -> dict:
    """This family's alert settings (defaults + saved changes)."""
    fam = store.get_family(elder_user_id)
    return policy.settings_from_json(fam["settings"] if fam else None)


async def scam_checked(bot, elder_user_id: int, result, ref_id: Optional[int] = None) -> int:
    """After a scam check of the elderly user's message."""
    decision = policy.decide_scam(result.risk, result.confidence, settings_for(elder_user_id))
    return await _handle(bot, elder_user_id, "scam", ref_id, decision,
                         {"risk": result.risk, "confidence": result.confidence,
                          "scam_type": result.scam_type, "signals": result.signals},
                         lambda label: M.family_scam_alert(label, result.risk, result.scam_type))


async def dose_missed(bot, elder_user_id: int, dose_id: int, med_name: str, at) -> int:
    decision = policy.decide_missed_dose(settings_for(elder_user_id))
    return await _handle(bot, elder_user_id, "missed_dose", dose_id, decision,
                         {"medicine": med_name, "time": at.isoformat()},
                         lambda label: M.family_dose_alert(label, med_name, at))


async def bill_due(bot, elder_user_id: int, bill, days_left: int) -> int:
    decision = policy.decide_bill(days_left, bill["status"] == "paid", settings_for(elder_user_id))
    return await _handle(bot, elder_user_id, "bill_due", bill["id"], decision,
                         {"doc_type": bill["doc_type"], "amount": bill["amount"],
                          "due_date": bill["due_date"], "days_left": days_left},
                         lambda label: M.family_bill_alert(label, bill["doc_type"],
                                                           bill["amount"], bill["due_date"]))


async def fake_news_checked(bot, elder_user_id: int, fc_result) -> int:
    """After a fact-check. Only a CONFIRMED false/misleading verdict counts as fake
    news; "couldn't verify" is never reported to the family as fake."""
    if fc_result.status != "match" or fc_result.match.verdict not in ("false", "misleading"):
        return 0
    decision = policy.decide_fake_news(settings_for(elder_user_id))
    m = fc_result.match
    return await _handle(bot, elder_user_id, "fake_news", None, decision,
                         {"verdict": m.verdict, "publisher": m.publisher, "url": m.url,
                          "similarity": m.similarity, "confidence": fc_result.confidence},
                         lambda label: M.family_fake_news_alert(label, m.verdict))

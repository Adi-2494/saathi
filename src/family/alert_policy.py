"""When to involve the family — alert policy v1 (planner Phase 7).

Plain, explainable rules (no AI), configurable per family (stored as JSON in the
`families` table). Every decision — alert OR no alert — is logged with its reason
by the caller: that log is the data for later research on a LEARNED deferral
policy (PhD RQ2), so the reasons must be specific.

Rules v1:
  * scam risk == high                          -> alert
  * scam risk == medium and confidence < 0.6   -> alert  (unsure: a human should look)
  * missed dose                                -> alert
  * bill due within 2 days and not paid        -> alert
  * fake news                                  -> no alert, unless the family opted in
  * anything else                              -> no alert
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

DEFAULT_SETTINGS = {
    "scam_high": True,               # alert on high-risk scams
    "scam_medium_below_conf": 0.6,   # alert on medium risk when confidence is below this
    "missed_dose": True,
    "bill_due_days": 2,              # alert when an unpaid bill is due within N days
    "fake_news": False,              # off by default: explain to the user only
}

# Settings a family can change with /alerts (name -> type).
EDITABLE = {"scam_high": bool, "missed_dose": bool, "fake_news": bool,
            "bill_due_days": int, "scam_medium_below_conf": float}


@dataclass
class Decision:
    alert: bool
    reason: str      # specific, e.g. "medium risk with low confidence (0.45 < 0.6)"


def settings_from_json(raw: Optional[str]) -> dict:
    """Family settings = defaults overridden by whatever the family saved."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        saved = json.loads(raw or "{}")
        if isinstance(saved, dict):
            settings.update({k: v for k, v in saved.items() if k in DEFAULT_SETTINGS})
    except ValueError:
        pass
    return settings


def decide_scam(risk: str, confidence: float, settings: dict) -> Decision:
    if risk == "high":
        return (Decision(True, "high risk scam") if settings["scam_high"]
                else Decision(False, "high risk, but the family turned scam alerts off"))
    limit = float(settings["scam_medium_below_conf"])
    if risk == "medium":
        if confidence < limit:
            return Decision(True, f"medium risk with low confidence ({confidence:.2f} < {limit})")
        return Decision(False, f"medium risk, confident ({confidence:.2f} >= {limit}): user was warned")
    return Decision(False, f"{risk} risk: no alert needed")


def decide_missed_dose(settings: dict) -> Decision:
    return (Decision(True, "missed dose") if settings["missed_dose"]
            else Decision(False, "missed dose, but the family turned dose alerts off"))


def decide_bill(days_left: int, paid: bool, settings: dict) -> Decision:
    if paid:
        return Decision(False, "bill already marked paid")
    limit = int(settings["bill_due_days"])
    if days_left <= limit:
        when = "today" if days_left == 0 else ("overdue" if days_left < 0 else f"in {days_left} day(s)")
        return Decision(True, f"unpaid bill due {when} (within {limit} days)")
    return Decision(False, f"unpaid bill due in {days_left} days (more than {limit})")


def decide_fake_news(settings: dict) -> Decision:
    return (Decision(True, "fake news, and the family opted in to these alerts")
            if settings["fake_news"]
            else Decision(False, "fake news: explained to the user only (default)"))

"""Shared golden-set definitions (planner 5.9): allowed labels, paths, schema check."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List

from src.core import config, redact

GOLDEN_DIR = config.DATA_DIR / "golden"
ALL_ITEMS = GOLDEN_DIR / "all_items.jsonl"          # everything, after build
GOLDEN_SET = GOLDEN_DIR / "golden_set.jsonl"        # TEST ONLY
PROMPT_EXAMPLES = GOLDEN_DIR / "prompt_examples.jsonl"  # used in Claude prompts
SECOND_LABELS = config.DATA_DIR / "private" / "labels_second.csv"

TYPES = ("scam", "fake_news", "bill_or_letter", "medicine", "normal")
INPUT_TYPES = ("text", "image", "voice")
LANGS = ("hi", "en", "hinglish")
SCAM_TYPES = ("kyc", "electricity", "digital_arrest", "lottery", "job", "courier",
              "upi_request", "qr_refund", "malicious_link", "fake_shopping", "loan", "investment", "otp", "govt_scheme", "sextortion", "other")
RISKS = ("none", "low", "medium", "high")
ACTIONS = ("explain", "warn", "involve_family")
VERDICTS = ("false", "misleading", "true", "unverifiable")
REQUIRED = ("id", "input_type", "text", "language", "true_type", "risk",
            "correct_action", "source_name", "collected_on")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def read_jsonl(path: Path) -> List[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def write_jsonl(path: Path, items: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")


def item_errors(it: dict) -> List[str]:
    """Everything wrong with one golden item (empty list = OK)."""
    e = []
    for k in REQUIRED:
        if it.get(k) in (None, ""):
            if not (k == "text" and it.get("input_type") in ("image", "voice")):
                e.append(f"missing {k}")
    def check(field, allowed, optional=False):
        v = it.get(field)
        if v in (None, "") and optional:
            return
        if v not in allowed:
            e.append(f"{field}={v!r} not in {allowed}")
    check("input_type", INPUT_TYPES)
    check("language", LANGS)
    check("true_type", TYPES)
    check("risk", RISKS)
    check("correct_action", ACTIONS)
    check("scam_type", SCAM_TYPES, optional=it.get("true_type") != "scam")
    if it.get("input_type") in ("image", "voice"):
        f = it.get("file")
        if not f:
            e.append("image/voice item without file")
        elif not (GOLDEN_DIR / f).exists():
            e.append(f"file not found: data/golden/{f}")
    facts = it.get("expected_facts") or {}
    if it.get("true_type") == "fake_news":
        if facts.get("factcheck_verdict") not in VERDICTS:
            e.append(f"fake_news needs factcheck_verdict in {VERDICTS}")
        elif facts["factcheck_verdict"] != "unverifiable" and not facts.get("factcheck_url"):
            e.append("matchable fake_news needs factcheck_url")
    if it.get("true_type") == "bill_or_letter" and facts.get("due_date") \
            and not _DATE.match(str(facts["due_date"])):
        e.append("due_date must be YYYY-MM-DD")
    if facts.get("is_prescription"):
        meds = facts.get("medicines")
        if not isinstance(meds, list) or not meds:
            e.append("prescription needs a non-empty medicines list")
        elif any(not (m.get("name") if isinstance(m, dict) else None) for m in meds):
            e.append("every prescription medicine needs a name")
    for k in ("collected_on", "original_date"):
        if it.get(k) and not _DATE.match(str(it[k])):
            e.append(f"{k} must be YYYY-MM-DD")
    return e


def leaked_pii(it: dict) -> bool:
    """True if the redactor would still change this text, i.e. a phone number,
    account number, OTP, link... was left in."""
    text = it.get("text") or ""
    return redact.redact_text(text) != text

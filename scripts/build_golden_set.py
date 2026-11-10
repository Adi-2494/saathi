"""Turn the collection CSVs into golden items (planner 5.2–5.9).

Reads whichever of these exist (templates with the right columns are in data/templates/):
  data/raw/scams.csv          data/raw/fake_news.csv      data/private/normal.csv
  data/private/bills.csv      data/private/medicines.csv  data/private/voice.csv
Masks personal details with src/core/redact.py (names and addresses must still be
removed BY HAND before), fills sensible defaults, and writes
data/golden/all_items.jsonl. Rows with problems are listed, not silently dropped.

Run:  python -m scripts.build_golden_set
Then: python -m scripts.dedupe_and_split
"""
from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path
from typing import Dict, List

from src.core import config, redact
from src.understand import language
from scripts.golden_common import ALL_ITEMS, item_errors, write_jsonl

RAW, PRIVATE = config.DATA_DIR / "raw", config.DATA_DIR / "private"


def _num(v):
    v = (v or "").replace(",", "").replace("₹", "").strip()
    try:
        return float(v) if v else None
    except ValueError:
        return None


def _base(row: dict, prefix: str, i: int, true_type: str, input_type: str = "text") -> dict:
    text = (row.get("text") or row.get("transcript") or "").strip()
    return {
        "id": (row.get("id") or "").strip() or f"{prefix}_{i:04d}",
        "input_type": input_type,
        "text": redact.redact_text(text),
        "file": None,
        "language": (row.get("language") or "").strip().lower() or (language.detect(text) if text else "en"),
        "true_type": true_type,
        "scam_type": None,
        "risk": (row.get("risk") or "").strip().lower(),
        "correct_action": (row.get("correct_action") or "").strip().lower(),
        "expected_facts": {},
        "reason": (row.get("reason") or "").strip(),
        "source_name": (row.get("source_name") or "").strip(),
        "source_url": (row.get("source_url") or "").strip(),
        "original_date": (row.get("original_date") or "").strip(),
        "collected_on": (row.get("collected_on") or "").strip() or date.today().isoformat(),
        "label_by": [x.strip() for x in (row.get("label_by") or "aditi").split(";") if x.strip()],
    }


def from_scam(row, i):
    it = _base(row, "scam", i, "scam")
    it["scam_type"] = (row.get("scam_type") or "other").strip().lower()
    it["risk"] = it["risk"] or "high"
    it["correct_action"] = it["correct_action"] or "warn"
    if (row.get("file") or "").strip():
        it["input_type"], it["file"] = "image", row["file"].strip()
    return it


def from_fake_news(row, i):
    it = _base(row, "fake", i, "fake_news")
    verdict = (row.get("factcheck_verdict") or "").strip().lower()
    if (row.get("in_database") or "").strip().lower() in ("no", "n", "false", "0"):
        verdict = "unverifiable"
    it["expected_facts"] = {"factcheck_verdict": verdict,
                            "factcheck_url": (row.get("factcheck_url") or "").strip()}
    it["risk"] = it["risk"] or ("none" if verdict == "true" else "low")
    it["correct_action"] = it["correct_action"] or ("explain" if verdict == "true" else "warn")
    return it


def from_normal(row, i):
    it = _base(row, "normal", i, "normal")
    it["risk"] = it["risk"] or "none"
    it["correct_action"] = it["correct_action"] or "explain"
    return it


def from_bill(row, i):
    it = _base(row, "bill", i, "bill_or_letter", "image")
    it["file"] = (row.get("image_file") or "").strip()
    it["risk"], it["correct_action"] = it["risk"] or "none", it["correct_action"] or "explain"
    it["source_name"] = it["source_name"] or "own household bill"
    it["expected_facts"] = {"bill_type": (row.get("bill_type") or "").strip(),
                            "amount": _num(row.get("amount")),
                            "due_date": (row.get("due_date") or "").strip() or None,
                            "action_needed": (row.get("action_needed") or "").strip()}
    return it


def from_medicine(row, i):
    it = _base(row, "med", i, "medicine", "image")
    it["file"] = (row.get("image_file") or "").strip()
    it["risk"], it["correct_action"] = it["risk"] or "none", it["correct_action"] or "explain"
    it["source_name"] = it["source_name"] or "own photo of a medicine strip"
    it["expected_facts"] = {"medicine": (row.get("brand_name") or "").strip(),
                            "generic_name": (row.get("generic_name") or "").strip(),
                            "strength": (row.get("strength") or "").strip()}
    return it


def from_voice(row, i):
    it = _base(row, "voice", i, (row.get("true_type") or "").strip().lower(), "voice")
    it["file"] = (row.get("audio_file") or "").strip()
    it["scam_type"] = (row.get("scam_type") or "").strip().lower() or None
    it["source_name"] = it["source_name"] or "voice note from family (consent recorded)"
    it["expected_facts"] = {"transcript": it["text"]}
    if not it["risk"]:
        it["risk"] = "high" if it["true_type"] == "scam" else "none"
    if not it["correct_action"]:
        it["correct_action"] = "warn" if it["true_type"] in ("scam", "fake_news") else "explain"
    return it


SOURCES = [
    (RAW / "scams.csv", from_scam),
    (RAW / "fake_news.csv", from_fake_news),
    (PRIVATE / "normal.csv", from_normal),
    (PRIVATE / "bills.csv", from_bill),
    (PRIVATE / "medicines.csv", from_medicine),
    (PRIVATE / "voice.csv", from_voice),
]


def read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if any((v or "").strip() for v in r.values())]


def build(sources=SOURCES) -> tuple[list, list]:
    items, problems, ids = [], [], set()
    for path, convert in sources:
        if not path.exists():
            continue
        for i, row in enumerate(read_csv(path), 1):
            it = convert(row, i)
            errs = item_errors(it)
            if it["id"] in ids:
                errs.append(f"duplicate id {it['id']}")
            if errs:
                problems.append(f"{path.name} row {i + 1} ({it['id']}): " + "; ".join(errs))
                continue
            ids.add(it["id"])
            items.append(it)
    return items, problems


def main() -> int:
    items, problems = build()
    if not items and not problems:
        print("❌ No collection CSVs found. Copy the templates from data/templates/ into "
              "data/raw/ and data/private/ and fill them in.")
        return 1
    write_jsonl(ALL_ITEMS, items)
    print(f"✅ {len(items)} items -> {ALL_ITEMS}")
    if problems:
        print(f"\n⚠️  {len(problems)} rows skipped — fix them and run again:")
        for p in problems:
            print("  •", p)
    print("\n⚠️  Names and addresses are NOT masked automatically: check them by hand.")
    print("Next: python -m scripts.dedupe_and_split")
    return 0


if __name__ == "__main__":
    sys.exit(main())

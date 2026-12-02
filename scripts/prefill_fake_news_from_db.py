"""Pre-fill data/raw/fake_news.csv with MATCHABLE golden items from our own
fact-check database (planner 5.3a).

These are REAL, licensed fact-checks you already downloaded. The script copies a
diverse set of false/misleading claims (with their real verdict, publisher and URL)
into the collection sheet. Your job after this: lightly reword each `text` into how
the message would actually arrive as a WhatsApp forward (the planner wants the viral
forward wording, not the fact-checker's summary). Verdict/URL are already correct.

It writes ONLY matchable items (in_database=yes). The 10–15 "unverifiable" golden
items (claims NOT in the database) you still collect by hand.

    python -m scripts.prefill_fake_news_from_db            # ~28 items
    python -m scripts.prefill_fake_news_from_db --count 40
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from datetime import date

from src.core import config
from src.helpers import factcheck

OUT = config.DATA_DIR / "raw" / "fake_news.csv"
HEADER = ["id", "text", "language", "in_database", "factcheck_verdict", "factcheck_url",
          "risk", "correct_action", "reason", "source_name", "source_url",
          "original_date", "collected_on", "label_by"]
_STOP = set("the a an is are of to in for and on with your you will be has have from that this "
            "ka ke ki hai ko ke-liye aur par se ne kya नहीं है के का की को और पर से".split())


def _topic_key(claim: str) -> str:
    """A few significant words, so we don't pick many near-identical claims."""
    words = [w for w in re.findall(r"[\wऀ-ॿ]+", claim.lower()) if w not in _STOP and len(w) > 2]
    return " ".join(sorted(words[:4]))


def select(records: list, count: int) -> list:
    usable = [r for r in records
              if r.get("normalized_verdict") in ("false", "misleading")
              and r.get("url") and 40 <= len(r.get("claim", "")) <= 170]
    # Spread across the search topics and keep both languages, skip near-duplicates.
    by_query: dict = defaultdict(list)
    for r in usable:
        by_query[r.get("query", "")].append(r)
    picked, seen_topics = [], set()
    # round-robin over topics for variety; prefer a mix of hi + en
    queries = sorted(by_query, key=lambda q: -len(by_query[q]))
    want_hi = count // 3
    hi = 0
    while len(picked) < count:
        progressed = False
        for q in queries:
            for r in by_query[q]:
                key = _topic_key(r["claim"])
                if key in seen_topics:
                    continue
                if r["language"] == "hi" and hi >= want_hi and len(picked) < count - (want_hi - hi):
                    pass  # allow, but we tried to reserve some hi slots
                seen_topics.add(key)
                picked.append(r)
                hi += r["language"] == "hi"
                progressed = True
                break
            if len(picked) >= count:
                break
        if not progressed:
            break
    return picked[:count]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=28)
    args = ap.parse_args()

    records = factcheck.load_records()
    if not records:
        print("❌ No fact-checks found. Build the database first "
              "(scripts.fetch_factchecks_google_api + build_factcheck_index).")
        return 1
    picked = select(records, args.count)
    today = date.today().isoformat()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerow(["# REWORD each 'text' into how the forward would really arrive "
                    "(emojis, 'forward to all', etc.). Verdict + URL are already correct. "
                    "Lines starting with # are ignored."] + [""] * (len(HEADER) - 1))
        for i, r in enumerate(picked, 1):
            w.writerow([
                f"fake_{i:04d}", r["claim"], r.get("language", "en"), "yes",
                r["normalized_verdict"], r["url"],
                "", "",                                   # risk, correct_action -> defaults
                "known viral claim, fact-checked false/misleading",
                r.get("publisher", ""), r["url"], r.get("review_date", ""), today, "aditi",
            ])

    langs = {}
    for r in picked:
        langs[r["language"]] = langs.get(r["language"], 0) + 1
    verds = {}
    for r in picked:
        verds[r["normalized_verdict"]] = verds.get(r["normalized_verdict"], 0) + 1
    print(f"✅ {len(picked)} matchable fake-news items -> {OUT}")
    print(f"   languages: {langs}   verdicts: {verds}")
    print("Next: reword each 'text' into forward style, then add 10–15 'unverifiable' items "
          "(claims NOT in the database) by hand.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

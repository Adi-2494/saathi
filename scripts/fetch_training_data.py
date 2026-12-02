"""Assemble a REAL training set for the optional Phase 10 scam classifier (planner 5.11).

Sources (real, licensed for research — never AI-generated):
  1. UCI SMS Spam Collection — 5,574 real SMS labelled spam/ham (Almeida & Gómez
     Hidalgo, 2011). English, older: expect a domain gap with Indian scams; this
     is a BASELINE, reported honestly.
  2. Your own human-approved scam examples from the learning loop
     (data/private/learned_examples.csv), if present — real Indian messages.

Writes data/public_datasets/train_messages.csv  (columns: text, label, source, language).
label = scam | normal.

IMPORTANT: this is TRAINING data only. The golden set (data/golden/) is the TEST
set and is NEVER mixed in — the classifier is always judged on the real golden set.

    python -m scripts.fetch_training_data
    python -m scripts.fetch_training_data --no-uci   # only your own examples
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

from src.core import config

UCI_URL = "https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip"
OUT = config.DATA_DIR / "public_datasets" / "train_messages.csv"
LEARNED = config.DATA_DIR / "private" / "learned_examples.csv"
# spam == a scam/unwanted message for our binary task; ham == a normal message.
_UCI_LABEL = {"spam": "scam", "ham": "normal"}


def fetch_uci() -> list:
    """Download + parse the UCI SMS Spam Collection into (text, label) rows."""
    print(f"Downloading UCI SMS Spam Collection…\n  {UCI_URL}")
    req = urllib.request.Request(UCI_URL, headers={"User-Agent": "saathi-rakshak-research"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        blob = resp.read()
    rows = []
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        name = next((n for n in z.namelist() if "SMSSpamCollection" in n), None)
        if not name:
            raise RuntimeError("SMSSpamCollection not found in the zip")
        for line in z.read(name).decode("utf-8", "replace").splitlines():
            if "\t" not in line:
                continue
            label, text = line.split("\t", 1)
            label = _UCI_LABEL.get(label.strip().lower())
            text = text.strip()
            if label and text:
                rows.append({"text": text, "label": label,
                             "source": "UCI SMS Spam Collection (Almeida & Gomez Hidalgo 2011)",
                             "language": "en"})
    return rows


def read_learned() -> list:
    if not LEARNED.exists():
        return []
    out = []
    with LEARNED.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            text = (r.get("text") or "").strip()
            label = (r.get("label") or "").strip().lower()
            if text and label in ("scam", "normal"):
                out.append({"text": text, "label": label,
                            "source": "bot learning loop (human-approved)", "language": ""})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-uci", action="store_true", help="skip the UCI download")
    args = ap.parse_args()

    rows = []
    if not args.no_uci:
        try:
            rows += fetch_uci()
        except Exception as e:
            print(f"❌ Could not fetch UCI ({type(e).__name__}: {e}). "
                  "Re-run with internet, or use --no-uci.")
            if not LEARNED.exists():
                return 1
    learned = read_learned()
    rows += learned
    if not rows:
        print("Nothing to write. Approve some scam lessons first "
              "(scripts.review_scam_lessons) or allow the UCI download.")
        return 1

    # Drop exact-duplicate texts (keep the first).
    seen, unique = set(), []
    for r in rows:
        k = r["text"].strip().lower()
        if k not in seen:
            seen.add(k)
            unique.append(r)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["text", "label", "source", "language"])
        w.writeheader()
        w.writerows(unique)

    scam = sum(r["label"] == "scam" for r in unique)
    print(f"✅ {len(unique)} training messages -> {OUT}")
    print(f"   scam: {scam}   normal: {len(unique) - scam}   "
          f"(from UCI: {len(unique) - len(learned)}, your own: {len(learned)})")
    print("⚠️  UCI is English and older — a domain gap with Indian scams. The headline "
          "result is always on OUR golden set, never UCI's own split.")
    print("The golden TEST set (data/golden/) is never added here.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

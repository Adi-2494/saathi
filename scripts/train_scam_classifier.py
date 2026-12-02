"""Train the small scam classifier on REAL public data (planner Phase 10).

Pipeline: TF-IDF (word 1-2 grams + char 2-5 grams) -> Logistic Regression.
Char n-grams handle Hinglish spelling. Trained on:
  - data/public_datasets/train_messages.csv  (UCI SMS Spam + any approved examples;
    build it with scripts.fetch_training_data), or the raw Kaggle spam.csv, and
  - data/private/learned_examples.csv         (human-approved, if present).

The real golden set (data/golden/) is NEVER used for training — it is the test
set, kept separate so the headline result stays honest.

    python -m scripts.train_scam_classifier
    python -m scripts.train_scam_classifier --test-size 0.2
Saves models/scam_classifier.joblib and prints held-out metrics on the PUBLIC
data (indicative only — the real evaluation is scripts.compare_scam_configs on
the golden set).
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from src.core import config

PUBLIC = config.DATA_DIR / "public_datasets" / "train_messages.csv"
SPAM_CSV = config.DATA_DIR / "public_datasets" / "spam.csv"          # raw Kaggle file
LEARNED = config.DATA_DIR / "private" / "learned_examples.csv"
MODEL_PATH = config.ROOT / "models" / "scam_classifier.joblib"
SEED = 42


def _read_public() -> list:
    """Rows of (text, label) from train_messages.csv, or the raw Kaggle spam.csv."""
    rows = []
    if PUBLIC.exists():
        with PUBLIC.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                t, lab = (r.get("text") or "").strip(), (r.get("label") or "").strip().lower()
                if t and lab in ("scam", "normal"):
                    rows.append((t, lab))
    elif SPAM_CSV.exists():
        _map = {"spam": "scam", "ham": "normal"}
        with SPAM_CSV.open(encoding="latin-1") as f:
            for r in csv.reader(f):
                if len(r) >= 2 and r[0].lower() in _map and r[1].strip():
                    rows.append((r[1].strip(), _map[r[0].lower()]))
    return rows


def _read_learned() -> list:
    rows = []
    if LEARNED.exists():
        with LEARNED.open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                t, lab = (r.get("text") or "").strip(), (r.get("label") or "").strip().lower()
                if t and lab in ("scam", "normal"):
                    rows.append((t, lab))
    return rows


def build_pipeline():
    """TF-IDF word + char n-grams -> Logistic Regression (balanced classes)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import FeatureUnion, Pipeline

    features = FeatureUnion([
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2,
                                 sublinear_tf=True, strip_accents="unicode", lowercase=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2,
                                 sublinear_tf=True, lowercase=True)),
    ])
    clf = LogisticRegression(max_iter=1000, class_weight="balanced", C=4.0, random_state=SEED)
    return Pipeline([("tfidf", features), ("clf", clf)])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-size", type=float, default=0.2)
    args = ap.parse_args()

    data = _read_public()
    learned = _read_learned()
    data += learned
    if len(data) < 20:
        print("❌ Not enough training data. Run: python -m scripts.fetch_training_data")
        return 1

    # De-duplicate exact texts.
    seen, uniq = set(), []
    for t, lab in data:
        k = t.lower()
        if k not in seen:
            seen.add(k)
            uniq.append((t, lab))
    texts = [t for t, _ in uniq]
    labels = [lab for _, lab in uniq]
    n_scam = labels.count("scam")
    print(f"Training data: {len(uniq)} messages ({n_scam} scam, {len(uniq) - n_scam} normal; "
          f"{len(learned)} from your learning loop)")

    from sklearn.metrics import classification_report
    from sklearn.model_selection import train_test_split

    Xtr, Xte, ytr, yte = train_test_split(texts, labels, test_size=args.test_size,
                                           stratify=labels, random_state=SEED)
    pipe = build_pipeline()
    pipe.fit(Xtr, ytr)
    print("\nHeld-out metrics on PUBLIC data (indicative — English SMS, domain gap "
          "with Indian scams; the real test is scripts.compare_scam_configs):")
    print(classification_report(yte, pipe.predict(Xte), digits=3))

    # Refit on ALL data for the shipped model.
    pipe.fit(texts, labels)
    import joblib
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, MODEL_PATH)
    print(f"✅ Saved model -> {MODEL_PATH}")
    print("It is used as one EXTRA signal in src/helpers/scam.py when SCAM_CLASSIFIER=on.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

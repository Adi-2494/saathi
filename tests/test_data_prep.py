"""Tests for the data-prep helpers (fake-news prefill + training set). No network."""
import csv

from scripts import fetch_training_data as T
from scripts import prefill_fake_news_from_db as P


def _rec(claim, verdict="false", lang="en", url="https://fc.example/x", query="q"):
    return {"claim": claim, "normalized_verdict": verdict, "language": lang, "url": url,
            "query": query, "publisher": "PIB", "review_date": "2025-01-01"}


def test_prefill_select_keeps_only_matchable_and_varied():
    records = [
        _rec("Government is giving free laptops to all students who register online now", query="laptop"),
        _rec("Government is giving free laptops to all students who register online today", query="laptop"),  # near-dup
        _rec("RBI has banned the old 500 rupee note from next month across India", "misleading", query="note"),
        _rec("This is TRUE and should be kept out of the set entirely always", "true", query="x"),      # not matchable
        _rec("short", query="y"),                                                                        # too short
        _rec("मोदी सरकार सभी को नवरात्रि पर एक साल का मुफ्त मोबाइल रिचार्ज दे रही है", lang="hi", query="recharge"),
    ]
    picked = P.select(records, count=10)
    claims = [r["claim"] for r in picked]
    assert all(r["normalized_verdict"] in ("false", "misleading") for r in picked)
    assert not any(c == "short" for c in claims)
    # the two near-identical laptop claims collapse to one topic
    assert sum("laptop" in c for c in claims) == 1
    assert any(r["language"] == "hi" for r in picked)


def test_read_learned_maps_labels(tmp_path, monkeypatch):
    p = tmp_path / "learned.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["text", "label", "scam_type"])
        w.writerow(["Scan this QR to receive your refund", "scam", "qr_refund"])
        w.writerow(["Happy Diwali to all", "normal", ""])
        w.writerow(["", "scam", "x"])            # empty text -> dropped
        w.writerow(["bad label row", "maybe", ""])  # bad label -> dropped
    monkeypatch.setattr(T, "LEARNED", p)
    rows = T.read_learned()
    assert [(r["text"], r["label"]) for r in rows] == [
        ("Scan this QR to receive your refund", "scam"), ("Happy Diwali to all", "normal")]
    assert all(r["source"].startswith("bot learning loop") for r in rows)


def test_uci_label_mapping():
    assert T._UCI_LABEL == {"spam": "scam", "ham": "normal"}

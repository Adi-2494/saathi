"""Tests for the golden-set scripts and evaluation metrics (Phase 9). No Claude, no files
outside tmp_path."""
import csv

import pytest

from eval import metrics as m
from eval import run_eval
from scripts import build_golden_set as B
from scripts import dedupe_and_split as D
from scripts import golden_common as G
from scripts import validate_golden_set as V
from src.core import redact


# --- metrics ---
def test_accuracy_and_confusion():
    assert m.accuracy(["a", "b", "a"], ["a", "a", "a"]) == pytest.approx(2 / 3)
    assert m.confusion(["a", "b"], ["a", "a"]) == {"a": {"a": 1}, "b": {"a": 1}}


def test_prf():
    r = m.prf([True, True, False, False], [True, False, True, False])
    assert (r["precision"], r["recall"], r["f1"]) == (0.5, 0.5, 0.5)
    assert m.prf([False], [False])["precision"] == 0.0     # nothing flagged: no crash


def test_cohen_kappa():
    assert m.cohen_kappa(list("aabb"), list("aabb")) == 1.0
    assert m.cohen_kappa(list("abab"), list("aabb")) == pytest.approx(0.0)
    assert m.cohen_kappa(list("aaaa"), list("aaaa")) == 1.0


def test_wer():
    assert m.wer("bank wale ka message aaya", "bank wale ka message aaya") == 0
    assert m.wer("bank wale ka message aaya", "bank wala ka message") == pytest.approx(2 / 5)
    assert m.wer("", "") == 0


def test_medicine_matching():
    assert m.norm_strength("5 MG") == m.norm_strength("5.0mg") == "5mg"
    assert m.name_matches("Amlodipine 5mg", ["Amlong", "Amlodipine Besylate"])
    assert not m.name_matches("Metformin", ["Amlodipine", None])


# --- redaction flags read back from stored (redacted) text ---
def test_flags_from_redacted_match_original_flags():
    raw = "Pay to raju123@ybl or call 9876543210, visit http://sbi-kyc.in/x OTP 482913"
    clean, flags = redact.redact(raw)
    assert redact.flags_from_redacted(clean) == flags
    assert redact.redact_text(clean) == clean               # redaction is stable


# --- build ---
def _write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def test_build_masks_details_fills_defaults_and_reports_bad_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "GOLDEN_DIR", tmp_path)
    scams, fake = tmp_path / "scams.csv", tmp_path / "fake.csv"
    _write(scams, open("data/templates/scams.csv").read().strip().split(","), [
        ["", "Your SBI KYC expired, call 9876543210 now", "en", "kyc", "", "", "", "RBI", "", "", "2026-11-01", "", ""],
        ["", "Win a lottery", "en", "not_a_type", "", "", "", "news", "", "", "2026-11-01", "", ""],
    ])
    _write(fake, open("data/templates/fake_news.csv").read().strip().split(","), [
        ["", "Free recharge for all", "en", "no", "", "", "", "", "", "Alt News", "", "", "2026-11-01", ""],
    ])
    items, problems = B.build([(scams, B.from_scam), (fake, B.from_fake_news)])
    assert len(items) == 2 and len(problems) == 1 and "not_a_type" in problems[0]
    s = items[0]
    assert "9876543210" not in s["text"] and "[PHONE]" in s["text"]
    assert (s["id"], s["risk"], s["correct_action"]) == ("scam_0001", "high", "warn")
    assert items[1]["expected_facts"]["factcheck_verdict"] == "unverifiable"


def test_schema_and_privacy_checks():
    good = {"id": "n1", "input_type": "text", "text": "Happy Diwali", "language": "en",
            "true_type": "normal", "risk": "none", "correct_action": "explain",
            "source_name": "family", "collected_on": "2026-11-01"}
    assert G.item_errors(good) == []
    assert G.item_errors({**good, "risk": "huge"})
    assert G.item_errors({**good, "true_type": "fake_news"})      # needs a verdict
    assert not G.leaked_pii(good)
    assert G.leaked_pii({**good, "text": "call 9876543210"})


# --- dedupe + split ---
def _it(i, text, t="scam", d="2026-01-01", kind="text"):
    return {"id": i, "text": text, "true_type": t, "input_type": kind, "original_date": d}


def test_dedupe_keeps_one_of_near_copies():
    kept, dropped = D.dedupe([_it("a", "Your KYC is expired click link now"),
                              _it("b", "your KYC is expired!! click link now"),
                              _it("c", "Electricity will be cut tonight call officer")])
    assert [k["id"] for k in kept] == ["a", "c"] and dropped == [("b", "a")]


def test_split_oldest_go_to_examples_and_families_stay_together():
    items = [_it("old1", "Your electricity will be disconnected tonight call [PHONE]", d="2024-01-01"),
             _it("old1b", "Dear consumer your electricity will be disconnected tonight call [PHONE] now", d="2026-06-01"),
             _it("old2", "You won KBC lottery 25 lakh send fee", d="2024-02-01"),
             _it("new", "Digital arrest CBI officer video call", d="2026-10-01"),
             _it("photo", "", d="2020-01-01", kind="image")]
    test, examples = D.split(items)
    ex_ids = {e["id"] for e in examples}
    assert {"old1", "old1b"} <= ex_ids                  # a family is never split
    assert "new" in {t["id"] for t in test} and "photo" in {t["id"] for t in test}
    assert not ex_ids & {t["id"] for t in test}


def test_kappa_from_second_labeller_file(tmp_path):
    items = [{"id": f"x{i}", "true_type": t, "risk": "none", "correct_action": "explain"}
             for i, t in enumerate(["scam", "normal", "scam", "normal"])]
    p = tmp_path / "second.csv"
    _write(p, ["id", "true_type", "risk", "correct_action"],
           [["x0", "scam", "none", "explain"], ["x1", "normal", "none", "explain"],
            ["x2", "normal", "none", "explain"]])
    k = V.kappas(items, p)
    assert k["n"] == 3 and k["true_type_disagree"] == ["x2"]


# --- evaluation scoring (no pipeline run) ---
def test_compute_scores_a_small_run():
    items = [
        {"id": "s1", "true_type": "scam", "input_type": "text", "text": "kyc", "risk": "high", "correct_action": "involve_family"},
        {"id": "n1", "true_type": "normal", "input_type": "text", "text": "hi", "risk": "none", "correct_action": "explain"},
        {"id": "f1", "true_type": "fake_news", "input_type": "text", "text": "x", "risk": "low", "correct_action": "warn",
         "expected_facts": {"factcheck_verdict": "false", "factcheck_url": "u"}},
        {"id": "f2", "true_type": "fake_news", "input_type": "text", "text": "y", "risk": "low", "correct_action": "warn",
         "expected_facts": {"factcheck_verdict": "unverifiable"}},
        {"id": "b1", "true_type": "bill_or_letter", "input_type": "image", "text": "", "risk": "none", "correct_action": "explain",
         "expected_facts": {"amount": 1850.0, "due_date": "2026-11-05"}},
    ]
    base = {"seconds": 1.0, "claude_calls": 1, "family_alert": False, "transcript": ""}
    preds = [
        {**base, "id": "s1", "routed": "scam", "risk": "high", "action": "involve_family", "family_alert": True},
        {**base, "id": "n1", "routed": "scam", "risk": "medium", "action": "warn"},       # false alarm
        {**base, "id": "f1", "routed": "fake_news", "risk": "none", "action": "warn", "fc_verdict": "false"},
        {**base, "id": "f2", "routed": "fake_news", "risk": "none", "action": "explain", "fc_verdict": "true"},  # wrong verdict
        {**base, "id": "b1", "routed": "bill_or_letter", "risk": "none", "action": "explain",
         "amount": 1850.0, "due_date": "2026-11-04"},
    ]
    r = run_eval.compute(items, preds)
    assert r["router"]["accuracy"] == pytest.approx(4 / 5)
    assert r["scam"]["recall"] == 1.0 and r["scam"]["precision"] == 0.5
    assert r["scam"]["false_alarm_rate"] == 1.0
    assert r["factcheck"]["verdict_accuracy"] == 1.0
    assert r["factcheck"]["couldnt_verify_accuracy"] == 0.0 and r["factcheck"]["wrong_verdicts"] == 1
    assert r["bill"]["amount_exact"] == 1.0 and r["bill"]["due_date_exact"] == 0.0
    assert r["alert_policy"]["family_alerts_per_100"] == 20.0
    assert r["examples_of_errors"]
    assert "| Router | Accuracy | 80.0%" in run_eval.report(r, used_cache=False)


def test_failed_items_are_counted_not_crashing():
    items = [{"id": "a", "true_type": "normal", "input_type": "text", "text": "x", "risk": "none", "correct_action": "explain"}]
    r = run_eval.compute(items, [{"id": "a", "error": "boom"}])
    assert r["n_failed"] == 1 and r["n_evaluated"] == 0


def test_build_reads_phase0_sheets_and_skips_comments_and_placeholders(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "GOLDEN_DIR", tmp_path)
    (tmp_path / "audio").mkdir()
    (tmp_path / "audio" / "v1.ogg").write_bytes(b"x")
    fake, voice = tmp_path / "fake.csv", tmp_path / "voice.csv"
    _write(fake, ["id", "text", "verdict", "source_name", "source_url", "original_date",
                  "collected_on", "language", "golden_role"], [
        ["# verdict one of: ..."],
        ["", "Free laptops", "false", "PIB", "https://example.pib.gov.in/1", "", "2026-10-27", "en", "db"],
        ["", "Cancel twice at ATM", "false", "Vishvas", "https://vishvasnews.com/atm", "", "2026-11-01", "en", "matchable"],
        ["", "Turmeric at 3 AM", "unverified", "WhatsApp", "", "", "2026-11-01", "en", "unverifiable"],
        ["", "In the database already", "false", "Alt News", "https://altnews.in/x", "", "2026-11-01", "en", "db"],
    ])
    _write(voice, ["file", "transcript", "intended_type", "language", "consent_note", "collected_on"], [
        ["v1.ogg", "Beta yeh bank wale ka message hai", "scam", "hinglish", "Mausi agreed", "2026-11-01"],
    ])
    items, problems = B.build([(fake, B.from_fake_news), (voice, B.from_voice)])
    assert len(problems) == 1 and "placeholder" in problems[0]        # the example.* row
    facts = {i["text"]: i["expected_facts"] for i in items if i["true_type"] == "fake_news"}
    assert facts == {"Cancel twice at ATM": {"factcheck_verdict": "false",
                                             "factcheck_url": "https://vishvasnews.com/atm"},
                     "Turmeric at 3 AM": {"factcheck_verdict": "unverifiable", "factcheck_url": ""}}
    v = next(i for i in items if i["input_type"] == "voice")
    assert v["file"] == "audio/v1.ogg" and v["scam_type"] == "other" and v["true_type"] == "scam"


# --- prescriptions (Phase 6 feature in the golden set) ---
def test_parse_prescription_medicines():
    meds = B.parse_prescription_meds("Amlodipine 5mg 1-0-1; Metformin 500mg BD ; Atorvastatin 10 mg 0-0-1")
    assert [m["name"] for m in meds] == ["Amlodipine", "Metformin", "Atorvastatin"]
    assert meds[0]["strength"] == "5mg" and meds[0]["timing"] == "1-0-1"
    assert meds[1]["timing"] == "BD"
    assert B.parse_prescription_meds("") == []


def test_build_prescription_row(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "GOLDEN_DIR", tmp_path)
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "rx_0001.jpg").write_bytes(b"x")
    p = tmp_path / "rx.csv"
    _write(p, ["image_file", "medicines", "language", "consent_note", "collected_on"],
           [["rx_0001.jpg", "Amlodipine 5mg 1-0-1; Telma 40mg OD", "en", "A consented", "2026-11-18"]])
    items, problems = B.build([(p, B.from_prescription)])
    assert not problems and len(items) == 1
    f = items[0]["expected_facts"]
    assert f["is_prescription"] and [m["name"] for m in f["medicines"]] == ["Amlodipine", "Telma"]
    assert items[0]["true_type"] == "medicine" and items[0]["input_type"] == "image"
    assert G.item_errors(items[0]) == []


def test_prescription_schema_requires_medicines():
    base = {"id": "rx1", "input_type": "image", "file": None, "true_type": "medicine",
            "language": "en", "risk": "none", "correct_action": "explain",
            "source_name": "rx", "collected_on": "2026-11-18",
            "expected_facts": {"is_prescription": True, "medicines": []}}
    assert any("medicines" in e for e in G.item_errors(base))


def test_prescription_recall_scoring():
    items = [{"id": "rx1", "true_type": "medicine", "input_type": "image", "text": "", "file": "x.jpg",
              "risk": "none", "correct_action": "explain",
              "expected_facts": {"is_prescription": True,
                                 "medicines": [{"name": "Amlodipine"}, {"name": "Metformin"},
                                               {"name": "Atorvastatin"}]}}]
    preds = [{"id": "rx1", "routed": "medicine", "risk": "none", "action": "explain",
              "family_alert": False, "seconds": 2.0, "claude_calls": 1, "transcript": "",
              "rx_medicines": ["Amlodipine 5mg", "Metformin"]}]   # 2 of 3 found
    r = run_eval.compute(items, preds)
    assert r["prescription"]["n"] == 1 and r["prescription"]["total_medicines"] == 3
    assert r["prescription"]["medicine_recall"] == pytest.approx(2 / 3)
    assert r["prescription"]["fully_read"] == 0.0
    assert r["medicine"]["n"] == 0            # a prescription is not counted as a strip

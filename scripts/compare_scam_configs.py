"""Compare scam-detection configurations on the real golden set (planner Phase 10).

Runs the golden set's scam + normal items through three setups and reports
precision / recall / F1 for "warned" (risk medium or high) plus the false-alarm
rate on genuine messages:

  1. rules only          — detect_signals + rule_risk (no AI)
  2. rules + Claude       — scam.analyze without the classifier
  3. rules + Claude + ML  — scam.analyze with the trained classifier as one signal

The headline evaluation is always on OUR golden set, never the classifier's own
public split. With a small golden set the numbers are indicative; they grow as
more real items are collected.

    python -m scripts.compare_scam_configs
    python -m scripts.compare_scam_configs --use-cache   # reuse cached Claude answers
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from eval import metrics as m
from src.core import config, llm, redact
from src.helpers import scam

GOLDEN = config.DATA_DIR / "golden"
WARN = ("medium", "high")


def load_items() -> list:
    path = GOLDEN / "golden_set.jsonl"
    if not path.exists():
        path = GOLDEN / "all_items.jsonl"
    if not path.exists():
        return []
    items = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [it for it in items if it.get("true_type") in ("scam", "normal")]


def rules_only(text, flags):
    return scam.rule_risk(scam.detect_signals(text, flags))


def evaluate(items, use_cache: bool) -> dict:
    if not use_cache:
        llm._cache_get = lambda key: None
    gold = [it["true_type"] == "scam" for it in items]
    normal_idx = [i for i, it in enumerate(items) if it["true_type"] == "normal"]

    configs = {"rules only": [], "rules + Claude": [], "rules + Claude + ML": []}
    for it in items:
        text = it.get("text") or ""
        flags = redact.flags_from_redacted(text)
        configs["rules only"].append(rules_only(text, flags) in WARN)
        configs["rules + Claude"].append(
            scam.analyze(text, flags, it.get("language", "en"), use_classifier=False).risk in WARN)
        configs["rules + Claude + ML"].append(
            scam.analyze(text, flags, it.get("language", "en"), use_classifier=True).risk in WARN)

    out = {}
    for name, preds in configs.items():
        r = m.prf(gold, preds)
        fa = m.mean([preds[i] for i in normal_idx]) if normal_idx else None
        out[name] = {**r, "false_alarm_rate": fa}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--use-cache", action="store_true")
    args = ap.parse_args()

    items = load_items()
    n_scam = sum(it["true_type"] == "scam" for it in items)
    if not items:
        print("❌ No golden scam/normal items. Build the golden set first.")
        return 1
    if not scam.config.SCAM_CLASSIFIER and not (config.ROOT / "models" / "scam_classifier.joblib").exists():
        print("⚠️  No trained model found — the ML column will match rules+Claude. "
              "Train it: python -m scripts.train_scam_classifier")

    print(f"Golden items: {len(items)} ({n_scam} scam, {len(items) - n_scam} normal)\n")
    res = evaluate(items, args.use_cache)

    print(f"{'config':<22} {'precision':>9} {'recall':>8} {'F1':>7} {'false-alarm':>12}")
    print("-" * 62)
    for name, r in res.items():
        fa = "–" if r["false_alarm_rate"] is None else m.pct(r["false_alarm_rate"])
        print(f"{name:<22} {m.pct(r['precision']):>9} {m.pct(r['recall']):>8} "
              f"{m.pct(r['f1']):>7} {fa:>12}")

    out = GOLDEN.parent.parent / "eval" / "results" / "scam_config_comparison.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"n": len(items), "n_scam": n_scam, "results": res}, indent=2))
    print(f"\nSaved -> {out}")
    print("Note: with a small golden set these are indicative; the ML model is trained on "
          "English SMS (domain gap). Report this honestly in RESULTS.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

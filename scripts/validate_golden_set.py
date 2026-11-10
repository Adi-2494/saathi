"""Check the golden set (planner 5.9 / data checkpoint).

Reports: total, counts per type / language / input type, schema errors,
items with personal details left in, overlap between the test set and the
prompt examples, and Cohen's kappa against a second labeller.

Second labeller: data/private/labels_second.csv with columns
  id,true_type,risk,correct_action
(they label from the text only, using docs/LABELLING_GUIDE.md, without seeing Aditi's labels).

Run:  python -m scripts.validate_golden_set
"""
from __future__ import annotations

import csv
import sys
from collections import Counter

from eval.metrics import cohen_kappa
from scripts.dedupe_and_split import normalise
from scripts.golden_common import (GOLDEN_SET, PROMPT_EXAMPLES, SECOND_LABELS, TYPES,
                                   item_errors, leaked_pii, read_jsonl)

TARGETS = {"scam": 40, "fake_news": 40, "normal": 40, "bill_or_letter": 15, "medicine": 15}


def kappas(items: list, path=SECOND_LABELS) -> dict:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        second = {r["id"].strip(): r for r in csv.DictReader(f) if r.get("id")}
    both = [it for it in items if it["id"] in second]
    out = {"n": len(both)}
    for field in ("true_type", "risk", "correct_action"):
        a = [it[field] for it in both]
        b = [second[it["id"]].get(field, "").strip().lower() for it in both]
        out[field] = cohen_kappa(a, b)
        out[field + "_disagree"] = [it["id"] for it, y in zip(both, b) if it[field] != y]
    return out


def main() -> int:
    test, examples = read_jsonl(GOLDEN_SET), read_jsonl(PROMPT_EXAMPLES)
    if not test:
        print("❌ No golden set. Run build_golden_set, then dedupe_and_split.")
        return 1
    items = test + examples
    errors = {it["id"]: item_errors(it) for it in items}
    errors = {k: v for k, v in errors.items() if v}
    leaks = [it["id"] for it in items if leaked_pii(it)]
    ex_texts = {normalise(e.get("text")) for e in examples}
    overlap = [it["id"] for it in test if it.get("text") and normalise(it["text"]) in ex_texts]

    print(f"Golden set: {len(test)} test items + {len(examples)} prompt examples\n")
    by_type = Counter(it["true_type"] for it in test)
    print("Per type (test set)     count / target")
    for t in TYPES:
        flag = "" if by_type[t] >= TARGETS[t] else "  ← below target"
        print(f"  {t:<20} {by_type[t]:>4} / {TARGETS[t]}{flag}")
    voice = sum(it["input_type"] == "voice" for it in test)
    print(f"  {'voice notes':<20} {voice:>4} / 10{'' if voice >= 10 else '  ← below target'}")
    print("Per language:", dict(Counter(it["language"] for it in test)))
    print("Per input type:", dict(Counter(it["input_type"] for it in test)))
    fn = [it for it in test if it["true_type"] == "fake_news"]
    unver = sum((it.get("expected_facts") or {}).get("factcheck_verdict") == "unverifiable" for it in fn)
    print(f"Fake news: {len(fn) - unver} matchable + {unver} unverifiable (target 25–30 + 10–15)")

    print(f"\nSchema errors: {len(errors)}")
    for k, v in errors.items():
        print(f"  • {k}: {'; '.join(v)}")
    print(f"Personal details left in: {len(leaks)}" + (f"  {leaks}" if leaks else ""))
    print(f"Test items also used as prompt examples: {len(overlap)}" + (f"  {overlap}" if overlap else ""))

    k = kappas(test)
    if k:
        print(f"\nCohen's kappa (second labeller, {k['n']} items; target ≥ 40):")
        for f in ("true_type", "risk", "correct_action"):
            print(f"  {f:<15} {k[f]:.2f}   disagreements: {k[f + '_disagree'][:10]}")
    else:
        print(f"\nKappa: no second labeller file yet ({SECOND_LABELS})")

    ok = not errors and not leaks and not overlap
    print("\n✅ Golden set is valid." if ok else "\n❌ Fix the problems above.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

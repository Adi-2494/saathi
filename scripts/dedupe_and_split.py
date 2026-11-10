"""Remove near-duplicates and split into test set vs prompt examples (planner 5.10).

1. Near-duplicates (same type, similarity > 90 after normalising) -> keep one.
2. "Families" (same scam template with small changes, similarity > 75) are kept
   together, so a test item never has a twin among the prompt examples.
3. Time-based split: the OLDEST families give 2 prompt examples per type (text
   items only); everything else -> golden_set.jsonl (test only, never in prompts).

Run:  python -m scripts.dedupe_and_split
"""
from __future__ import annotations

import re
import sys
from typing import List

from rapidfuzz import fuzz

from scripts.golden_common import ALL_ITEMS, GOLDEN_SET, PROMPT_EXAMPLES, read_jsonl, write_jsonl

DUP_SIMILARITY = 90
FAMILY_SIMILARITY = 75
EXAMPLES_PER_TYPE = 2


def normalise(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"\[[a-z:]+\]", " ", text)          # redaction tokens
    text = re.sub(r"[^\wऀ-ॿ]+", " ", text)
    return " ".join(text.split())


def _similar(a: dict, b: dict, threshold: int) -> bool:
    if a["true_type"] != b["true_type"]:
        return False
    na, nb = normalise(a.get("text")), normalise(b.get("text"))
    if not na or not nb:                     # photos without text: compare files only
        return bool(a.get("file")) and a.get("file") == b.get("file")
    return na == nb or fuzz.token_set_ratio(na, nb) > threshold


def dedupe(items: List[dict]) -> tuple[list, list]:
    kept, dropped = [], []
    for it in items:
        twin = next((k for k in kept if _similar(k, it, DUP_SIMILARITY)), None)
        if twin:
            dropped.append((it["id"], twin["id"]))
        else:
            kept.append(it)
    return kept, dropped


def families(items: List[dict]) -> List[List[dict]]:
    """Group items whose texts are close (union-find)."""
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if _similar(items[i], items[j], FAMILY_SIMILARITY):
                parent[find(i)] = find(j)
    groups: dict = {}
    for i, it in enumerate(items):
        groups.setdefault(find(i), []).append(it)
    return list(groups.values())


def _date(it: dict) -> str:
    return it.get("original_date") or it.get("collected_on") or "9999-99-99"


def split(items: List[dict]) -> tuple[list, list]:
    examples, test = [], []
    taken: dict = {}
    for fam in sorted(families(items), key=lambda f: min(_date(x) for x in f)):
        t = fam[0]["true_type"]
        usable = all(x["input_type"] == "text" and x.get("text") for x in fam)
        if usable and taken.get(t, 0) < EXAMPLES_PER_TYPE:
            taken[t] = taken.get(t, 0) + len(fam)
            examples += fam
        else:
            test += fam
    return test, examples


def main() -> int:
    items = read_jsonl(ALL_ITEMS)
    if not items:
        print("❌ Nothing to split. Run: python -m scripts.build_golden_set")
        return 1
    kept, dropped = dedupe(items)
    test, examples = split(kept)
    write_jsonl(GOLDEN_SET, test)
    write_jsonl(PROMPT_EXAMPLES, examples)
    print(f"{len(items)} items, {len(dropped)} near-duplicates removed")
    for d, t in dropped:
        print(f"  • {d} is a near-copy of {t}")
    print(f"✅ test set: {len(test)} -> {GOLDEN_SET}")
    print(f"✅ prompt examples: {len(examples)} -> {PROMPT_EXAMPLES}")
    print("Next: python -m scripts.validate_golden_set")
    return 0


if __name__ == "__main__":
    sys.exit(main())

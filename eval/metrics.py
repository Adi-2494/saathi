"""Evaluation metrics (planner Phase 9), written out by hand so each is easy to explain.

Plain-words meaning of each metric is in the docstrings; RESULTS.md repeats them.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Dict, Iterable, List, Sequence, Tuple


def accuracy(gold: Sequence, pred: Sequence) -> float:
    """Out of all items, the share the bot got right."""
    if not gold:
        return 0.0
    return sum(g == p for g, p in zip(gold, pred)) / len(gold)


def confusion(gold: Sequence, pred: Sequence) -> Dict[str, Dict[str, int]]:
    """Table: for each TRUE type, how many were predicted as each type."""
    table: Dict[str, Dict[str, int]] = {}
    for g, p in zip(gold, pred):
        table.setdefault(g, Counter())[p] += 1
    return {g: dict(c) for g, c in table.items()}


def prf(gold_pos: Sequence[bool], pred_pos: Sequence[bool]) -> Dict[str, float]:
    """Precision: of the items the bot FLAGGED, how many really were positive.
    Recall: of the REALLY positive items, how many the bot flagged.
    F1: one number balancing the two (their harmonic mean)."""
    tp = sum(g and p for g, p in zip(gold_pos, pred_pos))
    fp = sum((not g) and p for g, p in zip(gold_pos, pred_pos))
    fn = sum(g and (not p) for g, p in zip(gold_pos, pred_pos))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1,
            "tp": tp, "fp": fp, "fn": fn, "n": len(gold_pos)}


def per_class_prf(gold: Sequence[str], pred: Sequence[str]) -> Dict[str, Dict[str, float]]:
    """Precision/recall/F1 for each class, treating it as 'this class vs the rest'."""
    return {c: prf([g == c for g in gold], [p == c for p in pred]) for c in sorted(set(gold))}


def cohen_kappa(a: Sequence, b: Sequence) -> float:
    """Agreement between two labellers, corrected for agreeing by pure chance.
    1 = perfect, 0 = no better than chance. Above 0.6 is usually 'substantial'."""
    n = len(a)
    if n == 0:
        return 0.0
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    if expected == 1.0:
        return 1.0
    return (observed - expected) / (1 - expected)


def _words(text: str) -> List[str]:
    return re.findall(r"[\wऀ-ॿ]+", (text or "").lower())


def wer(reference: str, hypothesis: str) -> float:
    """Word error rate: (words substituted + deleted + inserted) / words in the
    reference. 0 = perfect transcript; 0.2 = about 1 word in 5 wrong."""
    r, h = _words(reference), _words(hypothesis)
    if not r:
        return 0.0 if not h else 1.0
    prev = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        cur = [i] + [0] * len(h)
        for j, hw in enumerate(h, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rw != hw))
        prev = cur
    return prev[-1] / len(r)


def norm_strength(s: str) -> str:
    """'5 mg' / '5MG' / '5.0mg' -> '5mg' (so the comparison ignores formatting)."""
    s = (s or "").lower().replace(" ", "")
    s = re.sub(r"(\d+)\.0+(?=\D|$)", r"\1", s)
    return s


def name_matches(expected: str, predicted: Iterable[str]) -> bool:
    """The expected medicine name (first word, e.g. 'amlodipine') appears in what the
    bot read (brand or generic name)."""
    exp = _words(expected)
    if not exp:
        return False
    core = exp[0]
    return any(core in _words(p) for p in predicted if p)


def mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"

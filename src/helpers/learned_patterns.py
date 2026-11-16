"""Scam patterns LEARNED after the bot was built (the "keeps improving" part).

New scam tricks appear all the time. When the bot misses one (a 👎 from a user,
or Claude flags a scam the rules didn't see), it is queued for review; a human
approves it with `python -m scripts.review_scam_lessons`, and the phrase lands in
data/scam_patterns/learned_patterns.json. This module re-reads that file whenever
it changes, so the running bot uses new patterns without a restart:
  * as a rule signal ("learned_strong" -> high risk, "learned_pattern" -> counts as one signal)
  * as a short "recently seen tricks" list inside the Claude prompt.

A human approves every pattern: nothing is learned automatically from untrusted messages.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date
from typing import List, Optional, Tuple

from ..core import config

log = logging.getLogger(__name__)

PATTERNS_FILE = config.DATA_DIR / "scam_patterns" / "learned_patterns.json"
PROMPT_MAX = 15

_cache = {"mtime": None, "patterns": []}


def _compile(p: dict):
    try:
        rx = p["phrase"] if p.get("regex") else re.escape(p["phrase"]).replace(r"\ ", r"\s+")
        return re.compile(rx, re.IGNORECASE)
    except (re.error, KeyError, TypeError):
        log.warning("bad learned pattern skipped: %r", p)
        return None


def patterns() -> List[dict]:
    """All approved patterns (re-read when the file changes)."""
    try:
        mtime = PATTERNS_FILE.stat().st_mtime
    except OSError:
        _cache.update(mtime=None, patterns=[])
        return []
    if mtime != _cache["mtime"]:
        try:
            raw = json.loads(PATTERNS_FILE.read_text(encoding="utf-8")).get("patterns", [])
        except (OSError, ValueError):
            log.warning("could not read %s", PATTERNS_FILE, exc_info=True)
            raw = []
        compiled = []
        for p in raw:
            rx = _compile(p)
            if rx is not None:
                compiled.append({**p, "_rx": rx})
        _cache.update(mtime=mtime, patterns=compiled)
    return _cache["patterns"]


def _matching(text: str) -> List[dict]:
    return [p for p in patterns() if p["_rx"].search(text or "")]


def match(text: str) -> List[Tuple[str, str]]:
    """Rule signals for learned patterns found in `text` (at most one per strength)."""
    out, seen = [], set()
    for p in _matching(text):
        code = "learned_strong" if p.get("strength") == "strong" else "learned_pattern"
        if code not in seen:
            seen.add(code)
            out.append((code, p.get("reason") or "it matches a scam trick reported recently"))
    return out


def type_for(text: str) -> Optional[str]:
    hits = _matching(text)
    return hits[0].get("scam_type") if hits else None


def prompt_block() -> str:
    ps = patterns()[-PROMPT_MAX:]
    if not ps:
        return ""
    lines = "\n".join(f"- {p.get('reason', '')} (e.g. \"{p['phrase'][:60]}\")" for p in ps)
    return f"Recently reported tricks (approved by a human reviewer):\n{lines}\n"


def add(phrase: str, scam_type: str, reason: str, strength: str = "normal",
        regex: bool = False, source: str = "") -> dict:
    """Append an approved pattern to the file. Raises ValueError for a bad regex."""
    if regex:
        re.compile(phrase)                                 # fail early on a bad regex
    data = {"patterns": []}
    if PATTERNS_FILE.exists():
        data = json.loads(PATTERNS_FILE.read_text(encoding="utf-8"))
    n = len(data["patterns"]) + 1
    p = {"id": f"p{n:03d}", "phrase": phrase, "regex": regex, "scam_type": scam_type,
         "reason": reason, "strength": strength, "added_on": date.today().isoformat(),
         "source": source}
    data["patterns"].append(p)
    PATTERNS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PATTERNS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return p

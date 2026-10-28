"""Detect the language of a text message: Hindi, English, or Hinglish.

Simple and fast (no AI): we look at the SCRIPT (Devanagari vs Latin letters) and
a small list of common romanised-Hindi words. Good enough to pick the reply
language; the planner's rule is "rules first, AI second".
"""
from __future__ import annotations

import re

# Devanagari Unicode block (Hindi script).
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_LATIN = re.compile(r"[A-Za-z]")

# Common Hindi words written in English letters (Hinglish signal).
_HINGLISH_WORDS = {
    "hai", "hai", "kya", "kyaa", "nahi", "nahin", "karo", "karna", "karna", "kaise",
    "kyun", "kyon", "paisa", "paise", "rupaye", "rupay", "bhej", "bhejo", "bheja",
    "account", "bank", "mujhe", "aap", "aapka", "apna", "yeh", "ye", "wo", "woh",
    "beta", "bete", "ji", "acha", "accha", "theek", "thik", "ho", "hoga", "chahiye",
    "kaun", "kahan", "kab", "abhi", "turant", "jaldi", "madad", "message", "msg",
    "number", "link", "click", "kardo", "karde", "dena", "lena", "mila", "aaya",
}


def detect(text: str) -> str:
    """Return 'hi', 'en', or 'hinglish'."""
    if not text or not text.strip():
        return "en"  # safe default

    has_devanagari = bool(_DEVANAGARI.search(text))
    has_latin = bool(_LATIN.search(text))

    # Both scripts in one message -> code-mixed.
    if has_devanagari and has_latin:
        return "hinglish"

    # Pure Devanagari -> Hindi.
    if has_devanagari:
        return "hi"

    # Only Latin letters: decide English vs romanised Hindi (Hinglish).
    words = re.findall(r"[a-zA-Z]+", text.lower())
    if words:
        hits = sum(1 for w in words if w in _HINGLISH_WORDS)
        # If a meaningful share of words are Hindi-in-Latin, call it Hinglish.
        if hits >= 2 or (hits / len(words)) >= 0.25:
            return "hinglish"
    return "en"

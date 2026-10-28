"""Privacy redaction — hide personal details BEFORE text is sent to Claude or stored.

Section 5.8 of the planner. We replace patterns we can detect reliably with safe
tokens, and we RETURN FLAGS (e.g. "a phone number was present") because those
facts are useful scam signals even after the number itself is hidden.

What we handle automatically (pattern-based, reliable):
  links, UPI IDs, PAN, Aadhaar, card numbers, OTPs, phone numbers, long account numbers.
What still needs MANUAL review (not reliably pattern-detectable):
  person names and street addresses — flagged for the human to check.

We deliberately do NOT redact currency amounts (₹ / Rs), because the bill helper
needs them (planner: "...unless they're needed for the task, e.g. the bill amount").
"""
from __future__ import annotations

import re
from typing import Dict, Tuple

# Known UPI payment-handle suffixes (the part after @). Used to spot UPI IDs.
_UPI_PSPS = (
    "ybl|okaxis|oksbi|okhdfcbank|okicici|paytm|apl|upi|ibl|axl|axisbank|hdfcbank|"
    "icici|sbi|yesbank|kotak|fbl|rbl|idfcbank|indus|cnrb|barodampay|pnb|jupiteraxis|airtel"
)

# Words that suggest a UPI handle belongs to a business, not a person.
_MERCHANT_HINTS = ("pay", "store", "mart", "services", "official", "merchant", "biz", "shop")


def _classify_upi(local_part: str) -> str:
    """Rough personal-vs-merchant guess (planner wants the pattern kept, not the ID)."""
    lp = local_part.lower()
    if any(h in lp for h in _MERCHANT_HINTS):
        return "[UPI:merchant]"
    return "[UPI:personal]"


def _defang_url(match: re.Match) -> str:
    """Keep only the DOMAIN of a link, with dots as [.] so it is never clickable."""
    url = match.group(0)
    # Drop scheme and anything from the first slash onward.
    no_scheme = re.sub(r"^[a-zA-Z]+://", "", url)
    domain = no_scheme.split("/")[0].split("?")[0]
    return domain.replace(".", "[.]")


# --- Ordered patterns. Order matters: specific/long patterns run before generic ones. ---
# Each entry: (name, compiled regex, replacement token or callable)
_RULES = [
    # 1) Links -> keep defanged domain only.
    ("link", re.compile(r"\b(?:https?://|www\.)[^\s]+", re.IGNORECASE), _defang_url),
    # 2) UPI IDs (local@psp) -> [UPI:personal] / [UPI:merchant]
    ("upi", re.compile(rf"\b([a-zA-Z0-9._-]+)@(?:{_UPI_PSPS})\b", re.IGNORECASE),
     lambda m: _classify_upi(m.group(1))),
    # 3) PAN: 5 letters, 4 digits, 1 letter
    ("pan", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"), "[PAN]"),
    # 4) Card: 16 digits in groups of 4
    ("card", re.compile(r"\b(?:\d[ -]?){15}\d\b"), "[CARD]"),
    # 5) Aadhaar: 12 digits, often 4-4-4
    ("aadhaar", re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b"), "[AADHAAR]"),
]

# OTP: a 4-8 digit code mentioned near the word OTP / code / ओटीपी.
_OTP_RE = re.compile(
    r"\b(\d{4,8})\b(?=[^\d]{0,20}(?:otp|code|ओटीपी|पासवर्ड|password))"
    r"|(?:otp|code|ओटीपी|पासवर्ड|password)[^\d]{0,20}\b(\d{4,8})\b",
    re.IGNORECASE,
)

# Indian mobile numbers: optional +91 / 0, then 10 digits starting 6-9 (allow one space).
_PHONE_RE = re.compile(r"(?:\+91[ -]?|\b0)?\b[6-9]\d{4}[ -]?\d{5}\b")

# Remaining long digit runs -> account numbers (9-18 digits).
_ACCOUNT_RE = re.compile(r"\b\d{9,18}\b")


def redact(text: str) -> Tuple[str, Dict[str, bool]]:
    """Redact PII from `text`.

    Returns:
        (redacted_text, flags) where flags marks which signals were present,
        e.g. {"phone": True, "upi": False, ...} — useful as scam features.
    """
    if not text:
        return "", {}

    flags: Dict[str, bool] = {}
    out = text

    # Apply the ordered rules.
    for name, pattern, repl in _RULES:
        if pattern.search(out):
            flags[name] = True
            out = pattern.sub(repl, out)

    # OTP (context-based): replace the captured digit group only.
    def _otp_sub(m: re.Match) -> str:
        flags["otp"] = True
        digits = m.group(1) or m.group(2)
        return m.group(0).replace(digits, "[OTP]")

    if _OTP_RE.search(out):
        out = _OTP_RE.sub(_otp_sub, out)

    # Phone numbers.
    if _PHONE_RE.search(out):
        flags["phone"] = True
        out = _PHONE_RE.sub("[PHONE]", out)

    # Whatever long digit runs remain are treated as account numbers.
    if _ACCOUNT_RE.search(out):
        flags["account"] = True
        out = _ACCOUNT_RE.sub("[ACCOUNT]", out)

    return out, flags


def redact_text(text: str) -> str:
    """Convenience wrapper when you only want the cleaned text."""
    return redact(text)[0]

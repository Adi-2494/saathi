"""Read QR codes in photos (scam helper: "scan this QR to RECEIVE money" tricks).

A UPI QR code always SENDS money from whoever scans it and enters their PIN; it
can never be used to receive money. So a QR shared with a "refund / prize /
cashback / you will get money" story is a scam.

`describe(path)` returns a short plain-text line that is ADDED to the photo's
text (after redaction the payee's UPI ID becomes [UPI:personal]/[UPI:merchant]),
plus flags the scam rules use:
    qr        -> the photo contains a QR code
    qr_upi    -> it is a UPI PAYMENT code (paying = money leaves your account)
    qr_link   -> it opens a web link
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

log = logging.getLogger(__name__)


@dataclass
class QRInfo:
    kind: str                       # "upi" | "link" | "text"
    payee: str = ""                 # UPI ID (pa=) — redacted before use
    payee_name: str = ""            # pn=
    amount: Optional[str] = None    # am=
    note: str = ""                  # tn= (e.g. "refund")
    url: str = ""
    raw: str = ""


def decode(path: str) -> List[str]:
    """All QR payloads found in the image ([] if none or on any error)."""
    try:
        import cv2
        img = cv2.imread(path)
        if img is None:
            return []
        det = cv2.QRCodeDetector()
        found = []
        ok, texts, _, _ = det.detectAndDecodeMulti(img)
        if ok:
            found = [t for t in texts if t]
        if not found:                                   # single-code fallback
            text, _, _ = det.detectAndDecode(img)
            found = [text] if text else []
        return list(dict.fromkeys(found))               # unique, in order
    except Exception:
        log.warning("QR decoding failed", exc_info=True)
        return []


def parse(payload: str) -> QRInfo:
    p = (payload or "").strip()
    if p.lower().startswith("upi://"):
        q = {k.lower(): v[0] for k, v in parse_qs(urlparse(p).query).items()}
        return QRInfo("upi", payee=q.get("pa", ""), payee_name=q.get("pn", ""),
                      amount=q.get("am"), note=q.get("tn", ""), raw=p)
    if p.lower().startswith(("http://", "https://", "www.")):
        return QRInfo("link", url=p, raw=p)
    return QRInfo("text", raw=p)


def describe(path: str) -> Tuple[str, Dict[str, bool]]:
    """('QR code: UPI payment code …', flags) — ('', {}) when there is no QR."""
    infos = [parse(x) for x in decode(path)]
    if not infos:
        return "", {}
    flags: Dict[str, bool] = {"qr": True}
    lines = []
    for q in infos:
        if q.kind == "upi":
            flags["qr_upi"] = True
            bits = [f"QR code: UPI PAYMENT code (scanning it SENDS money) to {q.payee or 'unknown'}"]
            if q.amount:
                bits.append(f"amount ₹{q.amount}")
            if q.note:
                bits.append(f"note: {q.note[:60]}")
            lines.append(", ".join(bits))
        elif q.kind == "link":
            flags["qr_link"] = True
            lines.append(f"QR code: opens a web link {q.url[:200]}")
        else:
            lines.append(f"QR code text: {q.raw[:200]}")
    return "\n".join(lines), flags

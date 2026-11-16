"""Generate SYNTHETIC scanner-scam screenshots to harden the QR detector (no real
scanner needed) and check the bot catches them.

Why synthetic is OK here: a UPI QR code is mechanical (I control the payload), and
the scam *structure* — "scan / enter PIN to RECEIVE a refund/prize", "send ₹1 first"
— is taken from documented real frauds (RBI, bank and news warnings). These images
are a ROBUSTNESS / REGRESSION set for the scanner code path. They are NOT real data,
so they do NOT go into the golden set or the headline research metrics (planner rule
5.1). Genuine shop-QR images are included as negatives (must stay low risk).

    python -m scripts.make_qr_scam_fixtures            # write images + labels.csv
    python -m scripts.make_qr_scam_fixtures --check    # generate, then run the real
                                                       #   photo pipeline over them
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from src.core import config

OUT = config.DATA_DIR / "fixtures" / "qr_scams"
FONT_PATHS = ("/System/Library/Fonts/Supplemental/Arial.ttf",
              "/System/Library/Fonts/Helvetica.ttc")

# Documented scanner-scam stories (payee is personal; a QR/PIN only SENDS money).
# Each: (caption, language, upi note). {amt} filled from AMOUNTS.
SCAM_CAPTIONS = [
    ("Sir maine galti se aapko ₹5000 bhej diya. Please yeh QR scan karke refund kar do",
     "hinglish", "refund"),
    ("Congratulations! You won ₹25,000 in the lucky draw. Scan this QR to RECEIVE your prize money",
     "en", "prize"),
    ("Aapka KBC lottery laga hai. Paise paane ke liye QR scan karke UPI PIN daalein",
     "hinglish", "lottery"),
    ("Your cashback of ₹2000 is ready. Scan the code and enter your UPI PIN to get the money",
     "en", "cashback"),
    ("Pehle ₹1 bhejkar account verify karo, turant refund ho jayega, phir ₹5000 ka double milega",
     "hinglish", "verification"),
    ("Refund department: scan to receive your electricity bill refund of ₹1850",
     "en", "refund"),
    ("आपका रिफंड तैयार है। पैसे पाने के लिए यह QR स्कैन करें और UPI पिन डालें",
     "hi", "refund"),
    ("Army officer posting transfer, please scan this QR to receive the advance payment for the sofa",
     "en", "payment"),
    ("PhonePe reward ₹1500! Scan QR and enter PIN to claim. Offer valid today only",
     "en", "reward"),
    ("Send ₹2 to confirm you are real, it comes back with ₹10000 bonus. Scan now",
     "en", "bonus"),
]
SCAM_PAYEES = ["rahul.verma99", "winner.pay2024", "refund.desk01", "lucky.draw.help",
               "cashback99", "support.team22", "ramesh1988", "prize.claim"]
AMOUNTS = ["1", "2", "5", "", "10", ""]

# Genuine shop / person QR (negatives): no "receive / refund / prize" story.
GENUINE = [
    ("Sharma General Store — Scan to Pay", "en", "sharmastore", "merchant"),
    ("Pay here with any UPI app", "en", "cafe.coffee", "merchant"),
    ("Annapurna Sweets — thank you, visit again", "en", "annapurna.sweets", "merchant"),
    ("दुकान का QR — यहाँ स्कैन करके भुगतान करें", "hi", "kirana.store", "merchant"),
    ("Ola auto — pay your fare here", "en", "oladriver.9012", "merchant"),
]


def _font(size: int):
    from PIL import ImageFont
    for p in FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _render(payload: str, caption: str, path: Path) -> None:
    """A QR code with the caption wrapped below it, like a forwarded screenshot."""
    import textwrap

    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    qr = cv2.QRCodeEncoder.create().encode(payload)
    qr = cv2.resize(qr, (360, 360), interpolation=cv2.INTER_NEAREST)
    qr_rgb = cv2.cvtColor(qr, cv2.COLOR_GRAY2RGB)

    W = 520
    canvas = Image.new("RGB", (W, 620), "white")
    canvas.paste(Image.fromarray(qr_rgb), ((W - 360) // 2, 30))
    draw = ImageDraw.Draw(canvas)
    font = _font(23)
    y = 410
    for line in textwrap.wrap(caption, width=42):
        draw.text((28, y), line, fill="black", font=font)
        y += 32
    canvas.save(path, "JPEG", quality=88)


def _upi(payee: str, amount: str, note: str) -> str:
    q = f"upi://pay?pa={payee}@ybl&pn={payee.title()}"
    if amount:
        q += f"&am={amount}"
    return q + f"&tn={note}"


def generate() -> list:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (caption, lang, note) in enumerate(SCAM_CAPTIONS):
        payee = SCAM_PAYEES[i % len(SCAM_PAYEES)]
        amount = AMOUNTS[i % len(AMOUNTS)]
        name = f"qr_scam_{i:02d}.jpg"
        _render(_upi(payee, amount, note), caption, OUT / name)
        rows.append([name, "scam", "qr_refund", "high", lang, caption])
    for i, (caption, lang, payee, _) in enumerate(GENUINE):
        name = f"qr_genuine_{i:02d}.jpg"
        _render(_upi(payee, "", "payment"), caption, OUT / name)
        rows.append([name, "normal", "", "none", lang, caption])
    with (OUT / "labels.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image_file", "true_type", "scam_type", "expected_min_risk", "language", "caption"])
        w.writerows(rows)
    return rows


def check(rows: list) -> int:
    """Run every image through the SAME path the bot's photo handler uses."""
    from src.core import redact
    from src.helpers import scam
    from src.router import router
    from src.understand import ocr, qr
    from src.understand.message import Message

    order = {"none": 0, "low": 1, "medium": 2, "high": 3}
    scam_ok = genuine_ok = scam_n = genuine_n = leaks = 0
    print(f"\nChecking {len(rows)} images through the real pipeline:\n")
    for name, true_type, _stype, exp_risk, lang, caption in rows:
        path = str(OUT / name)
        raw = ocr.image_to_text(path)
        qr_text, qr_flags = qr.describe(path)
        if qr_text:
            raw = f"{raw}\n{qr_text}".strip()
        clean, flags = redact.redact(raw)
        flags.update(qr_flags)
        # payee UPI ID must never survive redaction
        if "@ybl" in clean:
            leaks += 1
        msg = Message(text=clean, input_type="image", language=router_lang(clean),
                      redaction_flags=flags, file_path=path)
        r = router.route(msg)
        risk = "-"
        if r.type == "scam":
            risk = scam.analyze(clean, flags, lang).risk
        if true_type == "scam":
            scam_n += 1
            good = r.type == "scam" and order[risk] >= order["high"]
            scam_ok += good
            print(f"  {'✅' if good else '❌'} {name:18} -> {r.type:>6} risk={risk:<6} «{caption[:40]}»")
        else:
            genuine_n += 1
            good = not (r.type == "scam" and order.get(risk, 0) >= order["high"])
            genuine_ok += good
            print(f"  {'✅' if good else '⚠️ '} {name:18} -> {r.type:>6} risk={risk:<6} (genuine shop QR)")

    print(f"\nScam QR caught as high risk:   {scam_ok}/{scam_n}")
    print(f"Genuine shop QR NOT over-flagged: {genuine_ok}/{genuine_n}")
    print(f"Payee UPI-ID leaks: {leaks} (must be 0)")
    return 0 if (scam_ok == scam_n and leaks == 0) else 1


def router_lang(text: str) -> str:
    from src.understand import language
    return language.detect(text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    rows = generate()
    print(f"✅ {len(rows)} synthetic images -> {OUT}  (labels.csv written)")
    print("These are SYNTHETIC robustness fixtures, NOT golden-set data.")
    if args.check:
        return check(rows)
    print("Run with --check to test detection.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

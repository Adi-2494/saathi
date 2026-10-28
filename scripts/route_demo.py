"""Demo: route a batch of example messages and print how each was classified.

Run from the project root:
    python -m scripts.route_demo

These are GENERIC demo inputs to show the router working (rules + Claude) — they
are NOT golden-set data and are never used for evaluation. Rule-matched items are
free; the rest call Claude (haiku), so this uses a little Claude Pro usage.
"""
from src.router import router
from src.understand import language
from src.understand.message import Message
from src.core import redact

# (text, input_type) — a spread across all five types.
DEMO = [
    ("Electricity bill of Rs 1850 is due on 05/11/2026", "text"),
    ("AMLONG Amlodipine Tablets IP 5mg", "image"),
    ("Your SBI KYC is blocked. Verify now: http://sbi-kyc-update.xyz/login", "text"),
    ("URGENT: your parcel is held by customs, pay a fee to release it", "text"),
    ("Please install AnyDesk so our executive can help you", "text"),
    ("Forwarded: Government is giving Rs 5000 to everyone, click to claim", "text"),
    ("Happy Diwali to you and the family!", "text"),
    ("Rs 2,000 debited from your account via UPI. Not you? Call 1930.", "text"),
    ("Doctor appointment confirmed for Monday 10 AM", "text"),
    ("बधाई हो! आपने केबीसी लॉटरी में 25 लाख जीते हैं", "text"),
]


def main() -> None:
    print(f"{'#':>2}  {'SOURCE':6} {'CONF':>4}  {'TYPE':15} TEXT")
    print("-" * 90)
    for i, (text, itype) in enumerate(DEMO, 1):
        clean, flags = redact.redact(text)
        msg = Message(text=clean, input_type=itype, language=language.detect(clean),
                      raw_text=text, redaction_flags=flags)
        r = router.route(msg)
        print(f"{i:>2}  {r.source:6} {r.confidence:>4.2f}  {r.type:15} {clean[:50]}")


if __name__ == "__main__":
    main()

"""Demo: run the scam helper on 5 scam-like and 5 normal messages, show the risk.

Run from the project root:
    python -m scripts.scam_demo

Uses Claude (sonnet) for the verdict, so it spends a little Claude Pro usage.
These are GENERIC demo inputs, not golden-set data.
"""
from src.core import redact
from src.helpers import scam

EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟡", "none": "🟢"}

SCAMS = [
    "SBI: Your KYC is blocked. Verify now at http://sbi-kyc-update.xyz or account closes today.",
    "You WON Rs 25,00,000 in KBC lottery! Pay Rs 5000 processing fee to claim your prize.",
    "This is cyber police. A case is filed against you. Install AnyDesk so we can verify.",
    "Your electricity will be disconnected tonight. Pay immediately on this link to avoid it.",
    "Customs is holding your parcel. Share the OTP sent to your phone to release it.",
]
NORMALS = [
    "Happy Diwali to you and the whole family! See you on Sunday.",
    "Your Amazon order will be delivered today between 2 and 5 PM.",
    "Reminder: your doctor appointment is on Monday at 10 AM.",
    "Rs 2,000 debited from your account via UPI. Balance Rs 15,340.",
    "Beta, I reached home safely. Call me when you are free.",
]


def _run(title, items):
    print(f"\n=== {title} ===")
    for text in items:
        clean, flags = redact.redact(text)
        lang = "en"
        res = scam.analyze(clean, flags, lang)
        print(f"{EMOJI.get(res.risk, '?')} {res.risk:6} (rule={res.rule_risk}, ai={res.llm_risk})  {text[:55]}")


def main():
    _run("SCAM examples (expect 🔴 / 🟡)", SCAMS)
    _run("NORMAL examples (expect 🟢)", NORMALS)


if __name__ == "__main__":
    main()

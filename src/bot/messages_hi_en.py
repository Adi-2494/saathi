"""All user-facing bot replies, in simple Hindi + English, kept in ONE place.

Keeping every message here (not scattered in the code) means we can review the
wording, keep Hindi and English together, and translate easily later.
"""

# Shown on /start. Explains what the bot does and that family may be alerted,
# then asks for agreement (consent) before continuing. Section 1.5 of the planner.
CONSENT = (
    "🙏 नमस्ते! मैं *साथी-रक्षक* हूँ।\n"
    "मैं आपके मैसेज, फोटो और वॉइस नोट को समझने में मदद करता हूँ — "
    "धोखाधड़ी (scam), झूठी खबरें, बिल और दवाइयों के बारे में, आसान हिंदी या अंग्रेज़ी में।\n\n"
    "⚠️ ज़रूरी बात: अगर कोई खतरे वाली या ज़रूरी स्थिति हो, तो मैं आपके परिवार के "
    "किसी सदस्य को सूचना (alert) भेज सकता हूँ, ताकि वे आपकी मदद कर सकें।\n\n"
    "मैं कभी भी दवा या इलाज की सलाह नहीं देता — उसके लिए हमेशा अपने डॉक्टर से पूछें।\n\n"
    "आगे बढ़ने के लिए /agree टाइप करें। 🙏\n"
    "— — — — —\n"
    "🙏 Hello! I am *Saathi-Rakshak*.\n"
    "I help you understand messages, photos and voice notes — about scams, fake "
    "news, bills and medicines — in simple Hindi or English.\n\n"
    "⚠️ Important: if something looks risky or urgent, I may send an alert to a "
    "family member so they can help you.\n\n"
    "I never give medical or dosage advice — for that, always ask your doctor.\n\n"
    "Type /agree to continue. 🙏"
)

# What the user can do — shown after /agree and on /help, so they always
# know the next step (a silent or one-line reply feels like the bot is broken).
HELP = (
    "📋 आप मुझे यह भेज सकते हैं:\n"
    "1️⃣ कोई शक वाला मैसेज (बैंक, KYC, लॉटरी, पुलिस) — मैं बताऊँगा कि यह धोखाधड़ी है या नहीं 🔴🟡🟢\n"
    "2️⃣ WhatsApp पर आई कोई खबर — मैं जाँचूँगा कि यह सच है या झूठ\n"
    "3️⃣ बिल या सरकारी पत्र की फोटो — मैं रकम और आख़िरी तारीख बताऊँगा\n"
    "4️⃣ दवाई के पत्ते की फोटो — मैं दवाई का नाम पढ़कर बताऊँगा\n"
    "🎤 आप हिंदी या अंग्रेज़ी में वॉइस नोट भी भेज सकते हैं।\n\n"
    "👉 बस मैसेज फॉरवर्ड करें, फोटो भेजें या बोलकर भेजें।\n"
    "— — — — —\n"
    "📋 You can send me:\n"
    "1️⃣ A suspicious message (bank, KYC, lottery, police) — I'll tell you if it's a scam 🔴🟡🟢\n"
    "2️⃣ A news forward from WhatsApp — I'll check if it's true or fake\n"
    "3️⃣ A photo of a bill or letter — I'll tell you the amount and due date\n"
    "4️⃣ A photo of a medicine strip — I'll read the medicine name\n"
    "🎤 You can also send a voice note in Hindi or English.\n\n"
    "👉 Just forward the message, send a photo, or speak.\n"
    "Type /help any time to see this list again."
)

# Shown after the user agrees: thanks + the list of what they can do.
AGREED = (
    "✅ धन्यवाद! आपकी सहमति मिल गई। / Thank you! You're all set.\n\n" + HELP
)

# Generic safe error — the bot must never crash; it says this instead.
ERROR = (
    "माफ़ कीजिए, मैं इसे पढ़ नहीं पाया। कृपया दोबारा कोशिश करें।\n"
    "Sorry, I couldn't read that. Please try again."
)

# Gentle reminder to agree first.
PLEASE_AGREE = (
    "कृपया पहले /start पढ़ें और /agree टाइप करें। 🙏\n"
    "Please read /start first and type /agree. 🙏"
)

# Shown instantly while Claude is checking; replaced by the real answer.
CHECKING = "🔍 जाँच रहा हूँ, कृपया थोड़ा रुकें… / Checking, please wait…"

# Prefix for the "I read this" echo (Phase 2). The actual text follows.
READ_PREFIX = "📖 मैंने यह पढ़ा / I read:"

# Shown when OCR or speech-to-text found nothing usable.
COULD_NOT_READ = (
    "मुझे इसमें कोई शब्द नहीं मिला। कृपया साफ़ फोटो भेजें या मुख्य बातें टाइप करें।\n"
    "I couldn't find any words in that. Please send a clearer photo, or type the key details."
)

# Shown while a voice note is being transcribed (first one downloads the model).
TRANSCRIBING = (
    "🎧 आपका वॉइस नोट सुन रहा हूँ... (पहली बार थोड़ा समय लग सकता है)\n"
    "Listening to your voice note... (the first one may take a little longer)"
)

# Friendly bilingual label for each routed type (Phase 3 reply).
TYPE_LABELS = {
    "scam": "⚠️ धोखाधड़ी हो सकती है / possible scam",
    "fake_news": "📰 शायद झूठी खबर / possibly fake news",
    "bill_or_letter": "🧾 बिल या पत्र / a bill or letter",
    "medicine": "💊 दवाई / a medicine",
    "normal": "✅ सामान्य संदेश / a normal message",
}

# Line shown after "I read" telling the user what kind of message it looks like.
def routed_line(type_key: str, reason: str) -> str:
    label = TYPE_LABELS.get(type_key, type_key)
    why = f" — {reason}" if reason else ""
    return f"🔎 यह लगता है / This looks like: {label}{why}"


# --- Scam helper replies (Phase 4) ---
# Emoji + bilingual headline for each risk level.
SCAM_RISK_HEADER = {
    "high":   "🔴 बहुत ख़तरनाक — यह धोखाधड़ी लगती है / HIGH RISK — this looks like a scam",
    "medium": "🟡 सावधान — यह संदिग्ध है / BE CAREFUL — this looks suspicious",
    # "low" = nothing risky is asked for (no money/OTP/link/app), so it is shown
    # green; a yellow warning here caused false alarms on genuine messages.
    "low":    "🟢 ज़्यादातर ठीक लगता है, बस सतर्क रहें / Mostly okay — just stay alert",
    "none":   "🟢 ठीक लगता है / Looks okay",
}

# Always shown for scams (planner rule 1.5 / Phase 4).
SCAM_REPORT = (
    "🚨 शिकायत करें: cybercrime.gov.in पर या 1930 पर कॉल करें।\n"
    "Report at cybercrime.gov.in or call 1930."
)

# Safe fallback advice if Claude gives no steps.
SCAM_DEFAULT_ACTIONS = [
    "कोई लिंक न खोलें, OTP/PIN किसी को न बताएँ, पैसे न भेजें। "
    "Do not open links, do not share OTP/PIN, do not send money.",
    "किसी परिवार के सदस्य से पूछें। Ask a family member before doing anything.",
]


def scam_reply(result, language: str = "en") -> str:
    """Build the full scam message: risk headline + reasons + what to do + report line."""
    header = SCAM_RISK_HEADER.get(result.risk, SCAM_RISK_HEADER["medium"])
    lines = [header, ""]

    if result.reasons:
        lines.append("क्यों / Why:")
        lines += [f"• {r}" for r in result.reasons]
        lines.append("")

    actions = result.what_to_do or SCAM_DEFAULT_ACTIONS
    lines.append("क्या करें / What to do:")
    lines += [f"✅ {a}" for a in actions]
    lines.append("")

    # The reporting line is only for messages that really look like scams;
    # on a 🟢 message it would wrongly suggest something bad happened.
    if result.risk in ("medium", "high"):
        lines.append(SCAM_REPORT)
    return "\n".join(lines).rstrip()

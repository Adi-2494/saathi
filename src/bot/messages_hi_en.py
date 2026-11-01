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

# Shown instantly while Claude is thinking; replaced by the real answer.
CHECKING = "⏳ एक पल… / One moment…"

# Instant replies for simple chat (no Claude call: "hi" must feel instant).
SIMPLE_CHAT = {
    "greeting": "🙏 नमस्ते! कोई मैसेज, बिल या फोटो जाँचना हो तो भेज दीजिए।\n"
                "Hello! Send me any message, bill or photo you want me to check.",
    "thanks": "🙏 आपका स्वागत है! / You're welcome!",
    "bye": "🙏 अपना ध्यान रखिए! / Take care!",
    "ack": "👍",
}

# When the user corrects us ("it's a bill") and we re-check their previous item.
RECHECKED = "🔄 ठीक है, आपकी पिछली चीज़ फिर से देखी: / OK, I checked your previous item again:"

# If Claude is unavailable for a chat reply.
CHAT_FALLBACK = (
    "🙏 माफ़ कीजिए, अभी जवाब नहीं दे पाया। कोई मैसेज जाँचना हो तो उसे फॉरवर्ड करें, या /help लिखें।\n"
    "Sorry, I couldn't answer just now. To check something, forward it to me, or type /help."
)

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


# --- Bill / letter helper replies (Phase 5) ---
BILL_TYPE_LABELS = {
    "electricity": "बिजली का बिल / electricity bill",
    "water": "पानी का बिल / water bill",
    "gas": "गैस का बिल / gas bill",
    "mobile": "मोबाइल का बिल / mobile bill",
    "broadband": "इंटरनेट का बिल / internet bill",
    "credit_card": "क्रेडिट कार्ड का बिल / credit card bill",
    "property_tax": "प्रॉपर्टी टैक्स / property tax",
    "school_fee": "स्कूल फ़ीस / school fee",
    "bank_letter": "बैंक का पत्र / bank letter",
    "govt_letter": "सरकारी पत्र / government letter",
    "receipt": "रसीद / receipt",
    "other": "बिल या पत्र / bill or letter",
    "test": "टेस्ट बिल / test bill",
}

BTN_PAID = "✅ भुगतान हो गया / Paid"
BTN_LATER = "⏰ बाद में याद दिलाएँ / Remind later"

BILL_PAID_OK = "✅ बढ़िया! भुगतान दर्ज कर लिया, अब याद नहीं दिलाऊँगा। / Great — marked as paid. No more reminders."
BILL_ALREADY_PAID = "✅ यह बिल पहले ही भुगतान के रूप में दर्ज है। / This bill is already marked as paid."
BILL_NOT_FOUND = "माफ़ कीजिए, यह बिल नहीं मिला। / Sorry, I couldn't find that bill."
TEST_REMINDER_SET = "🧪 टेस्ट: 1 मिनट में याद दिलाऊँगा। / Test: I'll send a reminder in 1 minute."

# Always shown with bills: we only read the bill, we never take payments.
BILL_SAFETY = ("🔒 भुगतान सिर्फ़ आधिकारिक ऐप/वेबसाइट या दफ़्तर में करें। "
               "/ Pay only through the official app, website or office.")


def rupees(amount) -> str:
    """₹ with Indian digit grouping: 123456.5 -> ₹1,23,456.50 (whole rupees: no decimals)."""
    if amount is None:
        return "?"
    whole = int(amount)
    paise = round((amount - whole) * 100)
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups + [tail])
    return f"₹{s}" + (f".{paise:02d}" if paise else "")


def nice_date(d) -> str:
    """5 Nov 2026"""
    return f"{d.day} {d.strftime('%b %Y')}" if d else "?"


def bill_reply(result, reminder_times, today) -> str:
    """Explain the bill simply: what it is, how much, by when, what to do, reminders."""
    label = BILL_TYPE_LABELS.get(result.doc_type, BILL_TYPE_LABELS["other"])
    # A receipt is already paid: just say so, nothing else to do.
    if result.doc_type == "receipt":
        amt = f" — {rupees(result.amount)}" if result.amount else ""
        return (f"🧾 यह एक रसीद है (भुगतान हो चुका){amt}। कुछ करने की ज़रूरत नहीं। 👍\n"
                f"This is a receipt (already paid){amt}. Nothing to do. 👍")
    lines = [f"🧾 यह है / This is: {label}", ""]
    lines.append(f"💰 रकम / Amount: {rupees(result.amount)}" if result.amount
                 else "💰 रकम साफ़ नहीं दिखी / I couldn't read the amount clearly")
    lines.append(f"📅 आख़िरी तारीख / Due date: {nice_date(result.due_date)}" if result.due_date
                 else "📅 आख़िरी तारीख नहीं मिली / I didn't find a due date")
    if result.action_needed:
        lines += ["", f"👉 क्या करें / What to do: {result.action_needed}"]
    lines.append("")

    if result.due_date and result.due_date < today:
        lines.append("⚠️ यह तारीख निकल चुकी है — कृपया परिवार से बात करें। "
                     "/ This due date has already passed — please check with your family.")
    elif result.due_date and result.due_date == today and not reminder_times:
        lines.append("⚠️ आज आख़िरी दिन है! / Today is the last day to pay!")
    elif reminder_times:
        dates = [nice_date(t.date()) for t in reminder_times]
        lines.append(f"⏰ मैं आपको {' और '.join(dates)} को याद दिलाऊँगा। "
                     f"/ I'll remind you on {' and '.join(dates)}.")
    else:
        lines.append("ℹ️ आख़िरी तारीख नहीं मिली, इसलिए रिमाइंडर नहीं लगाया। "
                     "/ No due date found, so no reminder was set.")
    lines += ["", BILL_SAFETY]
    return "\n".join(lines)


def bill_reminder(doc_type, amount, due, today) -> str:
    """The reminder message itself."""
    label = BILL_TYPE_LABELS.get(doc_type, BILL_TYPE_LABELS["other"])
    if due and due == today:
        when = "आज आख़िरी दिन है! / Today is the last day!"
    elif due:
        days = (due - today).days
        when = f"{days} दिन बाकी / {days} day(s) left — due {nice_date(due)}"
    else:
        when = ""
    amt = f" {rupees(amount)}" if amount else ""
    return (f"⏰ याद दिलाना / Reminder: {label}{amt}\n{when}\n\n"
            "भुगतान हो गया हो तो ✅ दबाएँ। / Tap ✅ if you have paid.").replace("\n\n\n", "\n\n")


def bill_later_ok(at) -> str:
    t = at.strftime("%I:%M %p").lstrip("0")
    return f"⏰ ठीक है, {nice_date(at.date())} {t} पर फिर याद दिलाऊँगा। / OK, I'll remind you again on {nice_date(at.date())} at {t}."

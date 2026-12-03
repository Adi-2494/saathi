"""All user-facing bot replies, in simple Hindi + English, kept in ONE place.

Keeping every message here (not scattered in the code) means we can review the
wording, keep Hindi and English together, and translate easily later.
"""
from datetime import date


# Shown on /start. Explains what the bot does and that family may be alerted,
# then asks for agreement (consent) before continuing. Section 1.5 of the planner.
CONSENT = (
    "🙏 नमस्ते! मैं *साथी-रक्षक* हूँ।\n"
    "मैं आपके मैसेज, फोटो और वॉइस नोट को समझने में मदद करता हूँ — "
    "धोखाधड़ी (scam), झूठी खबरें, बिल और दवाइयों के बारे में, आसान हिंदी या अंग्रेज़ी में।\n\n"
    "⚠️ ज़रूरी बात: अगर कोई खतरे वाली या ज़रूरी स्थिति हो, तो मैं आपके परिवार के "
    "किसी सदस्य को सूचना (alert) भेज सकता हूँ, ताकि वे आपकी मदद कर सकें।\n\n"
    "मैं कभी भी दवा या इलाज की सलाह नहीं देता — उसके लिए हमेशा अपने डॉक्टर से पूछें।\n\n"
    "नए धोखों से सीखने के लिए, धोखाधड़ी वाले कुछ मैसेज (नाम-नंबर छिपाकर) सेव किए जा सकते हैं।\n\n"
    "आगे बढ़ने के लिए /agree टाइप करें। 🙏\n"
    "— — — — —\n"
    "🙏 Hello! I am *Saathi-Rakshak*.\n"
    "I help you understand messages, photos and voice notes — about scams, fake "
    "news, bills and medicines — in simple Hindi or English.\n\n"
    "⚠️ Important: if something looks risky or urgent, I may send an alert to a "
    "family member so they can help you.\n\n"
    "I never give medical or dosage advice — for that, always ask your doctor.\n\n"
    "To learn new scam tricks, some scam messages may be saved, with names and numbers hidden.\n\n"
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
    "💊 /addmed — दवा और समय जोड़ें / add a medicine and its times · /meds — your list\n"
    "👨‍👩‍👧 /family — परिवार को जोड़ें / link a family member for alerts\n"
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

# Unknown / mistyped command: say so and show what exists.
UNKNOWN_COMMAND = ("🤔 मैं यह कमांड नहीं जानता। / I don't know that command.\n\n"
                   "📋 कमांड / Commands:\n"
                   "/help — मैं क्या कर सकता हूँ / what I can do\n"
                   "/addmed — दवा जोड़ें / add a medicine\n"
                   "/meds — आपकी दवाइयाँ / your medicines\n"
                   "/cancel — रोकें / stop\n\n"
                   "कोई मैसेज या फोटो जाँचना हो तो बस भेज दें। / To check a message or photo, just send it.")

# When Claude itself is unavailable (planner rule 1.4: usage limit -> friendly message).
AI_UNAVAILABLE = {
    "limit": ("⏳ मेरा AI सहायक अभी इस्तेमाल की सीमा पर पहुँच गया है। कृपया थोड़ी देर बाद फिर भेजें।\n"
              "My AI helper has reached its usage limit for now. Please send this again a bit later."),
    "auth": ("⚠️ मेरा AI सहायक अभी जुड़ा नहीं है। कृपया बॉट चलाने वाले व्यक्ति को बताएँ।\n"
             "My AI helper isn't connected right now (login needed). Please tell the person who runs this bot."),
    "error": ("⏳ मेरा AI सहायक अभी जवाब नहीं दे रहा। कृपया थोड़ी देर बाद फिर कोशिश करें।\n"
              "My AI helper isn't responding right now. Please try again in a little while."),
}

# Added while Claude is paused and the small local backup model answered.
BACKUP_NOTE = ("ℹ️ मेरा मुख्य AI सहायक अभी आराम कर रहा है, यह आसान जाँच है। शक हो तो परिवार से पूछें।\n"
               "My main AI helper is resting; this is a simpler check. If unsure, ask your family.")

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



# --- Medicine helper (Phase 6) ---
# Always shown with medicine replies (planner Section 1.5).
MED_DOCTOR = "🩺 दवा से जुड़े किसी भी सवाल के लिए अपने डॉक्टर से पूछें। / For any medical question, ask your doctor."

BTN_TAKEN = "✅ ले ली / Taken"

MED_NOT_IN_LIST = ("⚠️ यह दवा आपकी सूची में नहीं है। कृपया परिवार या डॉक्टर से पूछें।\n"
                   "This medicine isn't in your list. Please ask your family or doctor.")
MED_UNREADABLE = ("मैं दवा का नाम साफ़ नहीं पढ़ पाया। कृपया पत्ते की साफ़ फोटो भेजें (नाम वाली तरफ़)।\n"
                  "I couldn't read the medicine name clearly. Please send a clear photo of the side with the name.")

# Guided /addmed: the bot asks step by step (no example medicine names, which
# looked like something the user had added).
ADDMED_ASK_NAME = ("💊 डॉक्टर के पर्चे (prescription) की फोटो भेजें — मैं दवाइयाँ और समय पढ़ लूँगा।\n"
                   "या दवा का नाम लिखें, जैसा पत्ते पर लिखा है।\n\n"
                   "📷 Send a photo of the doctor's prescription — I'll read the medicines and times.\n"
                   "Or type the medicine's name as written on the strip.\n"
                   "(रोकने के लिए / to stop: /cancel)")


def addmed_ask_times(name: str) -> str:
    return (f"⏰ {name} — डॉक्टर ने किस समय लेने को कहा है?\n"
            "जैसे: सुबह 8 और रात 9  ·  8 am 9 pm  ·  08:00 21:00\n"
            f"At what times did the doctor say to take {name}?\n"
            "For example: 8 am 9 pm  ·  subah 8 raat 9  ·  08:00 21:00\n"
            "(रोकने के लिए / to stop: /cancel)")


ADDMED_TIMES_AGAIN = ("मुझे समय समझ नहीं आया। ऐसे लिखें: सुबह 8 और रात 9  ·  8 am 9 pm\n"
                      "I couldn't understand the times. Please write them like: 8 am 9 pm  ·  subah 8 raat 9\n"
                      "(रोकने के लिए / to stop: /cancel)")
ADDMED_CANCELLED = "ठीक है, रद्द कर दिया। / OK, cancelled."
NOTHING_TO_CANCEL = "रद्द करने के लिए कुछ नहीं है। / There's nothing to cancel."
MEDS_EMPTY = ("💊 आपकी सूची में अभी कोई दवा नहीं है।\n"
              "Your medicine list is empty.\n\n"
              "दवा जोड़ने के लिए /addmed दबाएँ। / Tap /addmed to add one.")
DELMED_USAGE = "🗑️ हटाने के लिए नंबर के साथ लिखें / To remove one, type its number: /delmed 1"
DOSE_TAKEN_OK = "✅ बढ़िया! दर्ज कर लिया। / Great — noted as taken."
DOSE_NOT_FOUND = "माफ़ कीजिए, यह दवा का रिमाइंडर नहीं मिला। / Sorry, I couldn't find that dose."
DOSE_ALREADY = "✅ यह पहले ही दर्ज है। / This dose is already noted."
TEST_DOSE_SET = ("🧪 टेस्ट: 1 मिनट में दवा का रिमाइंडर आएगा। ✅ न दबाएँ तो 2 मिनट बाद 'छूटी' दर्ज होगी।\n"
                 "Test: a medicine reminder comes in 1 minute. If you don't tap ✅, it is "
                 "recorded as missed 2 minutes later.")


def _clock(at) -> str:
    return at.strftime("%I:%M %p").lstrip("0")


def _ampm(hhmm: str) -> str:
    h, m = (int(x) for x in hhmm.split(":"))
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def med_added(name: str, times: list) -> str:
    when = ", ".join(_ampm(t) for t in times)
    return (f"✅ जोड़ दिया / Added: {name}\n⏰ {when}\n"
            "मैं इन समय पर याद दिलाऊँगा। / I'll remind you at these times.\n\n"
            "➕ और दवा / Add another: /addmed  ·  📋 सूची / Your list: /meds\n\n" + MED_DOCTOR)


def meds_list(meds) -> str:
    lines = ["💊 आपकी दवाइयाँ / Your medicines:"]
    for i, m in enumerate(meds, 1):
        lines.append(f"{i}. {m['name']} — ⏰ {', '.join(_ampm(t) for t in m['times'].split(','))}")
    lines += ["", "➕ और दवा / Add another: /addmed", DELMED_USAGE]
    return "\n".join(lines)


def med_reply(result, match, strength_differs: bool) -> str:
    """Explain the strip: what the LABEL says + whether it is in the user's list."""
    name = " / ".join(x for x in (result.brand_name, result.generic_name) if x)
    lines = [f"💊 पत्ते पर लिखा है / The label says: {name}"
             + (f" {result.strength}" if result.strength else "")]
    if result.purpose_on_label:
        lines.append(f"📄 लेबल के अनुसार / Label says it is for: {result.purpose_on_label}")
    lines.append("")
    if match is None:
        lines.append(MED_NOT_IN_LIST)
    else:
        lines.append(f"✅ यह आपकी सूची में है / This is in your list: {match['name']}")
        lines.append(f"⏰ आपके समय / Your times: {match['times'].replace(',', ', ')}")
        if strength_differs:
            lines.append("⚠️ पत्ते की ताकत आपकी सूची से अलग है — परिवार या डॉक्टर से पूछें। "
                         "/ The strength on this strip is different from your list — "
                         "please check with your family or doctor.")
    lines += ["", MED_DOCTOR]
    return "\n".join(lines)


def dose_reminder(name: str, at) -> str:
    return (f"💊 दवा का समय / Medicine time: {name} ({_clock(at)})\n"
            "लेने के बाद ✅ दबाएँ। / Tap ✅ after you take it.")


def dose_missed(name: str, at) -> str:
    return (f"⏰ {_clock(at)} की दवा ({name}) की पुष्टि नहीं हुई। ले ली हो तो ✅ दबाएँ।\n"
            f"I didn't get a ✅ for your {_clock(at)} medicine ({name}). If you took it, tap ✅.")



# --- Prescription (read medicines + times from the doctor's prescription) ---
BTN_RX_SAVE = "✅ सेव करें / Save"
BTN_RX_CANCEL = "❌ रद्द / Cancel"
RX_NOTHING = ("मैं इस पर्चे से दवाइयाँ नहीं पढ़ पाया। कृपया साफ़, सीधी फोटो भेजें, या /addmed से एक-एक दवा जोड़ें।\n"
              "I couldn't read the medicines on this prescription. Please send a clear, straight photo, "
              "or add them one by one with /addmed.")
RX_CANCELLED = "ठीक है, कुछ सेव नहीं किया। / OK, nothing was saved."
RX_EXPIRED = "यह सूची पुरानी हो गई — कृपया पर्चे की फोटो फिर भेजें। / This list expired — please send the prescription again."


def _rx_line(i: int, m) -> str:
    extra = f" ({m.note})" if m.note else ""
    if m.end_date:
        extra += f" · {nice_date(date.fromisoformat(m.end_date))} तक / until"
    if m.unclear:
        extra += " ⚠️ साफ़ नहीं पढ़ा, कृपया जाँचें / not sure, please check"
    if m.as_needed:
        return f"{i}. {m.name} — ज़रूरत पर (SOS): रिमाइंडर नहीं / only when needed: no reminder{extra}"
    if not m.times:
        return f"{i}. {m.name} — ⚠️ समय साफ़ नहीं, नहीं जोड़ी / time not clear, not added — /addmed{extra}"
    return f"{i}. {m.name} — ⏰ {', '.join(_ampm(t) for t in m.times)}{extra}"


def rx_confirm(meds, header: str = "") -> str:
    """Show the list, and ask the user to check (and correct) it before saving."""
    lines = [header or "📝 मैंने पर्चे में यह पढ़ा / I read this on the prescription:", ""]
    lines += [_rx_line(i, m) for i, m in enumerate(meds, 1)]
    lines += ["",
              "👀 कृपया पर्चे से मिलाकर देखें। कुछ गलत हो तो बस लिख दें, जैसे: "
              "\"आख़िरी दवा दिन में 3 बार है\" या \"दूसरी हटा दो\"। सही हो तो ✅ दबाएँ।",
              "Please check this against the prescription. If something is wrong, just tell me, "
              "e.g. \"the last medicine is 3 times a day\" or \"remove the second one\". "
              "If it's right, tap ✅ Save.",
              "", MED_DOCTOR]
    return "\n".join(lines)


def rx_updated(meds, edit) -> str:
    """Acknowledge the user's correction and show the updated list."""
    if all(c.startswith("✅") for c in edit.changes):
        ack = "✅ ठीक है, यह सही है / OK, confirmed: " + ", ".join(c[2:] for c in edit.changes)
    else:
        ack = "👍 ठीक है, बदल दिया / OK, updated: " + ", ".join(edit.changes)
    if edit.reply:
        ack += f"\n{edit.reply}"
    return rx_confirm(meds, header=ack + "\n\n📝 नई सूची / Updated list:")


RX_EDIT_UNCLEAR = ("🤔 मैं समझ नहीं पाया क्या बदलना है। ऐसे लिखें: \"2 नंबर दिन में 2 बार\" या "
                   "\"आख़िरी वाली हटा दो\"।\n"
                   "I couldn't tell what to change. Try: \"number 2 is twice a day\" or "
                   "\"remove the last one\".")


def rx_refused(reply: str) -> str:
    """The user asked for advice / a change the doctor didn't make: politely correct."""
    return ("🙏 " + (reply or "मैं सिर्फ़ वही लिखता हूँ जो डॉक्टर ने लिखा है। / "
                     "I only copy what the doctor wrote.")
            + "\n\n" + MED_DOCTOR
            + "\n\nसूची अभी भी सेव होने का इंतज़ार कर रही है — ऊपर ✅ दबाएँ। "
              "/ The list above is still waiting for ✅ Save.")


def rx_saved(names: list) -> str:
    return ("✅ सेव हो गया, रिमाइंडर लग गए / Saved — reminders are set:\n"
            + "\n".join(f"• {n}" for n in names)
            + "\n\n📋 सूची / Your list: /meds")


# --- Family linking + alerts (Phase 7) ---
# Alerts use "they": we never guess anyone's gender.
FAMILY_DEFAULT_LABEL = "आपके परिवार के सदस्य / your family member"

_SCAM_KIND = {
    "kyc": "bank/KYC", "electricity": "electricity bill", "digital_arrest": "fake police / digital arrest",
    "lottery": "lottery/prize", "job": "fake job", "courier": "courier/parcel",
    "upi_request": "UPI payment", "qr_refund": "QR code / refund", "malicious_link": "dangerous link / app",
    "fake_shopping": "fake shopping", "loan": "loan", "investment": "investment",
    "otp": "OTP", "govt_scheme": "fake government scheme", "sextortion": "threat",
}


def family_code(code: str) -> str:
    return (f"👨‍👩‍👧 आपका परिवार कोड / Your family code: {code}\n\n"
            "इसे अपने परिवार के सदस्य को भेजें। वे इस बॉट में लिखें:\n"
            f"/join {code} पापा   (आपको क्या बुलाते हैं, वह भी लिख सकते हैं)\n\n"
            "Send this code to your family member. In this bot they type:\n"
            f"/join {code} Papa   (optionally with what they call you)\n\n"
            "⏰ कोड 24 घंटे चलेगा। जुड़ने से पहले मैं आपसे पूछूँगा। / The code works for 24 hours. "
            "I'll ask you before anyone is linked.")


JOIN_USAGE = ("👨‍👩‍👧 परिवार से जुड़ने के लिए उनका कोड लिखें / To link with your family member, type their code:\n"
              "/join 123456 Papa\n"
              "(कोड उन्हें /family लिखकर मिलेगा / they get the code by typing /family)")
JOIN_BAD_CODE = "❌ यह कोड सही नहीं है या पुराना हो गया। / That code is wrong or has expired."
JOIN_TOO_MANY = "⏳ बहुत बार गलत कोड। एक घंटे बाद कोशिश करें। / Too many wrong codes. Please try again in an hour."
JOIN_OWN_CODE = "🙂 यह आपका अपना कोड है — इसे परिवार को भेजें। / That's your own code — send it to your family."
JOIN_ALREADY = "✅ आप पहले से जुड़े हुए हैं। / You're already linked."
JOIN_WAITING = ("⏳ अनुरोध भेज दिया। उनकी मंज़ूरी के बाद आपको अलर्ट मिलेंगे।\n"
                "Request sent. You'll get alerts once they approve.")
BTN_ALLOW = "✅ हाँ, जोड़ें / Allow"
BTN_DENY = "❌ नहीं / Don't allow"
LINK_DENIED_ELDER = "ठीक है, नहीं जोड़ा। / OK, not linked."
LINK_DENIED_MEMBER = "❌ आपका अनुरोध मंज़ूर नहीं हुआ। / Your request was not approved."
LINK_GONE = "यह अनुरोध अब मौजूद नहीं है। / This request no longer exists."

# Told to the elderly user whenever their family was alerted (transparency).
FAMILY_INFORMED = "👨‍👩‍👧 मैंने आपके परिवार को भी बता दिया है। / I've also let your family know."


def link_request(member_name: str) -> str:
    return (f"👨‍👩‍👧 {member_name} आपके बारे में अलर्ट पाना चाहते हैं (जैसे धोखाधड़ी, छूटी दवा, बकाया बिल)।\n"
            "क्या आप इसकी अनुमति देते हैं?\n\n"
            f"{member_name} wants to get alerts about you (for example a likely scam, a missed "
            "medicine or an unpaid bill). Do you allow this?")


def link_approved_elder(member_name: str) -> str:
    return (f"✅ {member_name} जुड़ गए। हटाने के लिए /family देखें।\n"
            f"{member_name} is now linked. To remove them, see /family.")


def link_approved_member(label: str) -> str:
    return (f"✅ आप {label} से जुड़ गए। ज़रूरत पड़ने पर मैं आपको बताऊँगा: बड़ा धोखा, छूटी दवा, बकाया बिल।\n"
            f"You're now linked to {label}. I'll alert you when it matters: a likely scam, "
            "a missed medicine, or a bill due soon and unpaid.")


def family_overview(fam, members, elders, pending) -> str:
    lines = ["👨‍👩‍👧 परिवार / Family", ""]
    n = 0
    if members:
        lines.append("आपके बारे में अलर्ट पाते हैं / Get alerts about you:")
        for m in members:
            n += 1
            lines.append(f"{n}. {m['member_name']}")
    if elders:
        lines.append("आप इनके अलर्ट पाते हैं / You get alerts about:")
        for e in elders:
            n += 1
            lines.append(f"{n}. {e['elder_label']}")
    if pending:
        lines.append(f"⏳ मंज़ूरी बाकी / Waiting for approval: {', '.join(p['member_name'] for p in pending)}")
    if not (members or elders or pending):
        lines.append("अभी कोई जुड़ा नहीं है। / Nobody is linked yet.")
    if fam and fam["code"]:
        lines += ["", f"🔑 कोड / Code: {fam['code']} (24 घंटे / 24 hours)"]
    lines += ["", "➕ नया कोड / New code: /family code",
              "🔗 किसी के कोड से जुड़ें / Join someone: /join 123456",
              "🗑️ हटाएँ / Remove: /unlink 1", "⚙️ अलर्ट सेटिंग / Alert settings: /alerts"]
    return "\n".join(lines)


def family_scam_alert(label: str, risk: str, scam_type: str) -> str:
    kind = _SCAM_KIND.get(scam_type, "")
    what = f"{kind} " if kind else ""
    level = "बहुत ख़तरनाक / high risk" if risk == "high" else "संदिग्ध / suspicious"
    return (f"🚨 {label} को एक {what}धोखाधड़ी वाला मैसेज आया ({level})। उन्हें लिंक न खोलने और कुछ न "
            "बताने को कहा गया है। आप उन्हें फ़ोन कर सकते हैं।\n"
            f"{label} received a likely {what}scam ({'high risk' if risk == 'high' else 'suspicious'}). "
            "They were told not to click or share anything. You may want to call them.")


def family_dose_alert(label: str, med_name: str, at) -> str:
    t = _clock(at)
    return (f"💊 {label} ने {t} की दवा ({med_name}) लेने की पुष्टि नहीं की। आप हाल पूछ सकते हैं।\n"
            f"{label} hasn't confirmed their {t} medicine ({med_name}). You may want to check on them.")


def family_bill_alert(label: str, doc_type: str, amount, due_date: str) -> str:
    # Labels are "Hindi / English": use each half in its own language's sentence.
    bill_hi, _, bill_en = BILL_TYPE_LABELS.get(doc_type, BILL_TYPE_LABELS["other"]).partition(" / ")
    due = nice_date(date.fromisoformat(due_date)) if due_date else "?"
    return (f"🧾 {label} का {bill_hi} {rupees(amount)} {due} तक देना है, और अभी भुगतान दर्ज नहीं हुआ।\n"
            f"{label}'s {bill_en or bill_hi} of {rupees(amount)} is due {due} and isn't marked as paid yet.")


def alerts_settings(settings: dict) -> str:
    on = lambda v: "✅ on" if v else "❌ off"
    return ("⚙️ परिवार अलर्ट / Family alerts:\n"
            f"• scam_high — बड़ा धोखा / high-risk scam: {on(settings['scam_high'])}\n"
            f"• scam_medium_below_conf — संदिग्ध और अनिश्चित / medium risk when unsure (confidence below): "
            f"{settings['scam_medium_below_conf']}\n"
            f"• missed_dose — छूटी दवा / missed medicine: {on(settings['missed_dose'])}\n"
            f"• bill_due_days — बकाया बिल / unpaid bill due within (days): {settings['bill_due_days']}\n"
            f"• fake_news — झूठी खबर / fake news: {on(settings['fake_news'])}\n\n"
            "बदलने के लिए / To change: /alerts fake_news on  ·  /alerts bill_due_days 3")


ALERTS_ONLY_ELDER = ("⚙️ अलर्ट सेटिंग वही बदल सकते हैं जिनके बारे में अलर्ट जाते हैं (/family से कोड बनाने वाले)।\n"
                     "Only the person the alerts are about can change these settings.")
ALERTS_BAD = "मैं यह सेटिंग नहीं समझा। / I didn't understand that setting.\n"


# --- Fact-check helper replies (Phase 8) ---
# Every verdict shown comes from a REAL fact-check article, always with its link.
FACT_VERDICT_HEADER = {
    "false": "❌ यह खबर झूठी है / This is FALSE",
    "misleading": "⚠️ यह खबर भ्रामक है / This is MISLEADING (partly wrong or out of context)",
    "true": "✅ यह खबर सही है / This is TRUE",
}
FACT_ADVICE = {
    "false": "🙏 कृपया इसे आगे न भेजें / Please don't forward it.",
    "misleading": "🙏 कृपया इसे आगे न भेजें / Please don't forward it — it can mislead people.",
    "true": "👍 फ़ैक्ट-चेक के अनुसार यह सही है / Fact-checkers found this to be true.",
}
FACT_UNVERIFIED = (
    "🤔 मैं इसकी पुष्टि नहीं कर सका। कृपया अभी इसे आगे न भेजें।\n"
    "I couldn't verify this. Please don't forward it yet.\n\n"
    "आप यहाँ जाँच सकते हैं / You can check at: factcheck.pib.gov.in")


def factcheck_reply(result, language: str = "en") -> str:
    """Verdict + who checked it + link, or the honest 'couldn't verify'."""
    m = result.match
    if result.status != "match" or m is None or m.verdict not in FACT_VERDICT_HEADER:
        return FACT_UNVERIFIED
    when = ""
    if m.review_date:
        try:
            when = f", {nice_date(date.fromisoformat(m.review_date))}"
        except ValueError:
            when = f", {m.review_date}"
    claim = m.claim if len(m.claim) <= 220 else m.claim[:220] + "…"
    rating = f" — “{m.rating}”" if m.rating else ""
    return "\n".join([
        FACT_VERDICT_HEADER[m.verdict], "",
        f"दावा / Claim: {claim}",
        f"जाँच / Checked by: {m.publisher}{when}{rating}",
        f"🔗 {m.url}", "",
        FACT_ADVICE[m.verdict],
    ])


def family_fake_news_alert(label: str, verdict: str) -> str:
    word = "भ्रामक / misleading" if verdict == "misleading" else "झूठी / false"
    return (f"📰 {label} को एक {word.split(' / ')[0]} खबर मिली। उन्हें सही जानकारी और लिंक दे दिया गया है।\n"
            f"{label} received a {word.split(' / ')[1]} news forward. They were shown the "
            "fact-check and its link.")



# --- Learning loop (scam / fact-check feedback) ---
BTN_FB_UP = "👍 सही / Right"
BTN_FB_DOWN = "👎 गलत / Wrong"
FB_THANKS_UP = "🙏 धन्यवाद! / Thank you!"
FB_THANKS_DOWN = ("🙏 धन्यवाद, मैं इससे सीखूँगा। अगर आपको यह धोखा लगता है, तो पैसे न भेजें, लिंक न खोलें; "
                  "मदद के लिए 1930 पर कॉल करें।\n"
                  "Thank you, I'll learn from this. If you think it's a scam, don't pay or click; "
                  "call 1930 for help.")
FB_EXPIRED = "⌛ यह बटन पुराना हो गया / This button has expired."


# Shown when one user sends too many messages too fast (abuse throttle).
RATE_LIMITED = ("🙏 कृपया थोड़ा धीरे! आप बहुत तेज़ी से मैसेज भेज रहे हैं। एक मिनट रुककर फिर भेजें।\n"
                "Please slow down a little — you're sending messages very fast. "
                "Wait a minute and try again.")

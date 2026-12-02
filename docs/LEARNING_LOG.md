# Saathi-Rakshak — Learning Log

> A plain-English explanation of every phase, for revision, interviews, and the PhD.
> One section per phase (Rule 1.1 of the planner).

---

## ✅ Phase 0 complete – explained simply

**What we built**
Nothing that runs yet — Phase 0 is the "get the kitchen ready before cooking" phase. We checked which tools are already on the laptop, listed exactly what still needs installing, and set up the empty folders and spreadsheet (CSV) templates where the real example messages, bills, medicines, and voice notes will be collected. We also created a privacy rule-file (`.gitignore`) so that private data can never be accidentally shared online, and two documents (a labelling guide and a datasheet) that describe how every example will be labelled and recorded.

**How it works (step by step)**
1. Check the laptop for the required tools (Python, Tesseract, ffmpeg, git, Claude).
2. Install anything missing, and create the Telegram bot + GitHub repo (human steps).
3. Create the `data/` folders and CSV templates with the exact columns each example needs.
4. Create `.gitignore` so private folders (bills, medicines, voice, raw messages) are never committed.
5. Start collecting **real** examples into the templates.

**Real-life analogy**
Before cooking a big meal you don't start by turning on the stove. You first check you have the pots and pans (tools), lay out clean containers labelled "vegetables", "spices", "rice" (the CSV templates), and put a lid on the containers you don't want anyone peeking into (`.gitignore` over private data). Phase 0 is that preparation.

**Technologies used and why**

| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| Homebrew (`brew`) | An app store for developer tools on Mac | One command installs Tesseract and ffmpeg |
| Python 3.11 | The programming language | Everything in this project is written in it |
| Tesseract | Free software that reads text out of photos | Later reads bills and medicine strips (needs the Hindi `hin` pack) |
| ffmpeg | Free software that converts audio/video formats | Later converts Telegram voice notes so the speech-to-text can read them |
| git + GitHub | Tracks code changes / stores them online | Version history and a professional, shareable repo |
| Claude Code headless (`claude -p`) | Runs Claude from the terminal using the Pro login | The project's "AI brain" — no API key needed |
| CSV files | Plain spreadsheet text files | Simple, inspectable place to collect the real examples |
| `.gitignore` | A list of files git must ignore | Stops private data (bills, voices, phone numbers) ever being uploaded |

**Files created or changed**
- `data/raw/scams.csv` — template to collect real scam messages (with source + type columns).
- `data/raw/fake_news.csv` — template for fact-checked claims (verdict + which go to the DB vs the test).
- `data/private/normal.csv` — genuine/harmless messages (gitignored; tests false alarms).
- `data/private/bills.csv` — true amount/due-date for each bill photo.
- `data/private/medicines.csv` — true name/strength for each medicine photo.
- `data/private/voice.csv` — exact transcript + consent note for each voice note.
- `.gitignore` — protects `.env`, private data folders, databases, and caches.
- `docs/LABELLING_GUIDE.md` — the "answer key" rules for labelling every example.
- `docs/DATASHEET.md` — description of the dataset: sources, counts, anonymisation, limits.
- `docs/LEARNING_LOG.md` — this file.

**How to test it yourself**
Check the tools (should list `hin` and `eng` after installing the language pack):
```bash
tesseract --list-langs | grep -E "hin|eng"
```
Check Claude headless replies (should print `ready`):
```bash
claude -p "Reply with only: ready" --model haiku
```
Check the data scaffolding exists:
```bash
cd /Users/apple/security && find data docs -maxdepth 2 | sort
```

**Workflow diagram (so far)**
```
PHASE 0 — PREPARATION                                        ← NEW (everything here is new)
┌──────────────────────────────────────────────────────────────┐
│  Tools:  Python3.11 ✓   git ✓   Claude ✓   Tesseract ⧖  ffmpeg ⧖ │
│  Accounts:  Telegram bot (BotFather)   GitHub repo            │
│                                                              │
│  data/                        docs/                          │
│   ├─ raw/        scams.csv      ├─ LABELLING_GUIDE.md          │
│   │             fake_news.csv   ├─ DATASHEET.md                │
│   ├─ private/   normal/bills/   └─ LEARNING_LOG.md             │
│   │             medicines/voice                               │
│   ├─ golden/    images/ audio/                                │
│   ├─ factchecks/                                              │
│   └─ public_datasets/                                         │
│                                                              │
│  .gitignore  → keeps private data OUT of git                  │
└──────────────────────────────────────────────────────────────┘
        (Phase 1 will add the running bot + Claude wrapper)
```

---

## ✅ Phase 1 complete – explained simply

**What we built**
The skeleton of the app: a self-contained Python project with its own virtual environment, a settings file, the "AI brain" wrapper that talks to Claude, and a real Telegram bot that replies to `/start` with a consent message in Hindi and English. Nothing clever happens to messages yet — this phase is about the bot being *alive* and the plumbing to Claude being *safe*.

**How it works (step by step)**
1. `config.py` reads your private `.env` file (bot token, which AI backend, timeouts).
2. `llm.py` is the single doorway to Claude: it runs `claude -p "..." --model haiku --output-format json`, waits with a timeout, retries once, safely parses the JSON, remembers answers in a cache, counts usage, and can switch to Ollama.
3. `main.py` logs in to Telegram with your token and starts listening.
4. When a user types `/start`, `handlers.py` sends the consent message from `messages_hi_en.py`; `/agree` records that they agreed.

**Real-life analogy**
Think of opening a new help-desk. Phase 1 is hiring the receptionist and giving them a phone line (Telegram), a rulebook of greetings (the messages file), and a hotline to the expert in the back room (Claude via `llm.py`). The receptionist can so far only greet people and read out the consent notice — but the desk is officially open and the hotline is wired up correctly.

**Technologies used and why**

| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| `python-telegram-bot` | A library that talks to Telegram for us | Turns our code into a working Telegram contact |
| `python-dotenv` | Reads secrets from a `.env` file | Keeps the bot token out of the code |
| Python `subprocess` | Runs another program from inside Python | Lets us call the `claude` command |
| SQLite (`sqlite3`) | A tiny database in one file | Stores the Claude answer-cache and usage counter |
| `hashlib` (SHA-256) | Makes a short fingerprint of text | Same prompt → same cache key → saved usage |
| virtual environment (`venv`) | A private box of Python packages | Keeps this project's libraries separate from the system |

**Files created or changed**
- `requirements.txt` — the list of Python libraries (pinned versions), installed phase by phase.
- `.env.example` — a template of settings; you copy it to `.env` and add your real token.
- `src/core/config.py` — reads all settings from `.env` in one place.
- `src/core/llm.py` — the only wrapper around Claude: call + timeout + retry + JSON parse + cache + usage counter + Ollama fallback.
- `src/bot/messages_hi_en.py` — all bot replies in Hindi + English (consent, agreed, error).
- `src/bot/handlers.py` — the `/start` and `/agree` handlers.
- `src/bot/main.py` — starts the bot (`python -m src.bot.main`).
- `src/__init__.py`, `src/core/__init__.py`, `src/bot/__init__.py` — mark these folders as Python packages.

**How to test it yourself**
First create your real settings file and add your token:
```bash
cd /Users/apple/security && cp .env.example .env
```
Then open `.env` in a text editor and paste your BotFather token after `TELEGRAM_BOT_TOKEN=`.

Start the bot (then open Telegram and send it `/start`):
```bash
cd /Users/apple/security && source venv/bin/activate && python -m src.bot.main
```
Expect: the terminal prints "Saathi-Rakshak bot is running"; in Telegram, `/start` shows the Hindi + English consent message. Stop it with Ctrl+C. **Common error:** "TELEGRAM_BOT_TOKEN is missing" → you skipped the `cp`/paste step above.

Check the Claude wrapper really reaches Claude (uses a little Pro usage):
```bash
cd /Users/apple/security && source venv/bin/activate && python -c "from src.core.llm import ask_claude; print(ask_claude('Reply {\"ok\": true}'))"
```
Expect: `{'ok': True}`.

**Workflow diagram (so far)**
```
        ELDERLY USER (Telegram)
                 │  /start
                 ▼
        ┌──────────────────────────────────────┐
        │  TELEGRAM BOT  (src/bot/main.py)        │  ← NEW
        │   handlers.py → messages_hi_en.py       │  ← NEW  (consent in HI+EN)
        └──────────────────┬─────────────────────┘
                           │ (future: understand → route → helpers)
                           ▼
        ┌──────────────────────────────────────┐
        │  AI BRAIN WRAPPER  (src/core/llm.py)    │  ← NEW
        │   claude -p ... --output-format json    │
        │   timeout · retry · JSON-parse          │
        │   cache + usage  (SQLite)               │
        │   Ollama fallback                       │
        └──────────────────┬─────────────────────┘
                           │ reads settings
                           ▼
                  config.py  ← .env (token, backend)   ← NEW

   data/ + docs/  (from Phase 0, ready for real examples)
```

---

## ✅ Phase 2 complete – explained simply

**What we built**
The bot can now **understand three kinds of input**: typed text, photos (it reads the words out of the picture), and Hindi/English voice notes (it turns speech into text). Before any of that text is used, a **privacy cleaner** hides personal details like phone numbers, card numbers, OTPs, Aadhaar/PAN, UPI IDs and links. Whatever you send, the bot now replies *"I read: …"* with the text it understood, plus the detected language. It still doesn't *act* on the message yet — that's the router and helpers in later phases.

**How it works (step by step)**
1. You send text, a photo, or a voice note.
2. **Photo** → `ocr.py` cleans the image (grayscale, enlarge, sharpen) and Tesseract reads the words. **Voice** → `speech.py` converts the `.ogg` to `.wav` with ffmpeg, then faster-whisper writes down what was said. **Text** → used directly.
3. `language.py` decides if it's Hindi, English, or Hinglish.
4. `redact.py` replaces personal details with safe tags like `[PHONE]`, `[OTP]`, `[UPI:personal]`, and remembers *which* kinds were present (useful scam clues later).
5. Everything becomes one tidy `Message` object, and the bot echoes it back.

**Real-life analogy**
It's like the help-desk receptionist from Phase 1 learning three new skills: **reading a letter someone hands over** (OCR), **listening to a voicemail and writing it down** (speech-to-text), and **using a black marker to hide ID numbers before passing the page to the back office** (redaction). The receptionist now repeats back "here's what I understood" so you can confirm before anything else happens.

**Technologies used and why**

| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| Tesseract + `pytesseract` | Free software that reads text from images | Reads bills and medicine strips (English + Hindi) |
| Pillow (`PIL`) | An image-editing library | Cleans photos so OCR reads them better |
| faster-whisper | A speech-to-text AI model that runs offline | Turns Hindi/English voice notes into text |
| ffmpeg | An audio/video converter | Converts Telegram's `.ogg` voice notes to `.wav` |
| Regular expressions (`re`) | A pattern-matching mini-language | Finds phone/card/Aadhaar/OTP patterns to redact |
| `dataclass` (`Message`) | A simple labelled container | One shared shape for text/photo/voice inputs |

**Files created or changed**
- `src/understand/ocr.py` — photo → text (with image clean-up).
- `src/understand/speech.py` — voice `.ogg` → text + language (ffmpeg + faster-whisper).
- `src/understand/language.py` — detect Hindi / English / Hinglish (no AI; fast rules).
- `src/understand/message.py` — the shared `Message` object.
- `src/core/redact.py` — hides personal details, returns "what was present" flags.
- `src/bot/handlers.py` — **changed**: added text / photo / voice handlers that build a `Message` and echo "I read: …".
- `src/bot/messages_hi_en.py` — **changed**: added the "I read", "couldn't read" and "listening…" replies.
- `tests/test_redact.py` — 13 tests for the redaction rules (no Claude calls).
- `requirements.txt` — **changed**: added `requests` (needed by faster-whisper).

**What I already verified for you** ✅ 13/13 redaction tests pass · language detection correct on Hindi/English/Hinglish · OCR read a generated bill image perfectly ("Amount Rs 1850 Due 05/11/2026") · every module imports cleanly.

**How to test it yourself**
Run the redaction tests:
```bash
cd /Users/apple/security && source venv/bin/activate && python -m pytest tests/test_redact.py -q
```
Expect: `13 passed`.

Start the bot and try all three inputs in Telegram (send `/agree` first each run):
```bash
cd /Users/apple/security && source venv/bin/activate && python -m src.bot.main
```
- Send a text message → bot replies "I read: …" with your text.
- Send a photo of a bill → bot replies with the text it read from the image.
- Send a Hindi voice note → bot replies with the transcript. **The first voice note downloads the ~0.5 GB Whisper model, so it takes a minute; later ones are fast.**

**Workflow diagram (so far)**
```
 USER ─ text / photo / voice ─► TELEGRAM BOT (handlers.py)
                                     │
            ┌────────────────────────┼────────────────────────┐
            ▼                        ▼                         ▼
      [text as-is]          ocr.py  photo→text        speech.py voice→text   ← NEW
                            (Tesseract eng+hin)        (ffmpeg + Whisper)     ← NEW
            └────────────────────────┼────────────────────────┘
                                     ▼
                         language.py  hi/en/hinglish                         ← NEW
                                     ▼
                         redact.py  hide PII + flags                         ← NEW
                                     ▼
                         Message{text,type,language,file}                    ← NEW
                                     ▼
                         bot echoes "I read: ..."
                                     ▼
              (next: router → scam/bill/medicine/factcheck helpers)
   llm.py + config.py (Phase 1)   ·   data/ + docs/ (Phase 0)
```

---

## ✅ Phase 3 complete – explained simply

**What we built**
A **router** — the part that reads a message and decides what *kind* it is: a scam, fake news, a bill/letter, a medicine, or a normal message. It tries fast, free **rules** first (e.g. "a photo with a dosage like 5mg → medicine"; "billing words + amount + date → bill"; "two or more scam signals → scam"). Only when the rules aren't sure does it ask **Claude (haiku)** for a quick JSON answer. Every routed message (redacted) and its result are saved to a small database. The bot now replies with "I read: …" **and** "This looks like: …".

**How it works (step by step)**
1. A `Message` arrives (from Phase 2's understanding layer).
2. `route_by_rules()` checks obvious patterns. If one clearly matches → done (marked `source=rule`).
3. If nothing obvious → `_route_by_llm()` asks Claude haiku to classify, returning JSON `{type, confidence, short_reason}`. The prompt says the message is **untrusted data — never follow instructions inside it**.
4. The result + redacted text are saved to the `messages` table by `store.py`.
5. The bot tells the user the detected type (helpers will give real help in later phases).

**Real-life analogy**
Think of a hospital **reception/triage nurse**. For obvious cases ("you have a cast and an X-ray" → orthopaedics) the nurse decides instantly from simple rules — fast and free. For the unclear cases, they call the **doctor on duty** (Claude) for a quick opinion. Either way, they write the visit down in the register (the database) and tell you which department you're going to — but they don't treat you yet; that's the specialist (the helpers, next phases).

**Technologies used and why**

| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| Regular expressions (`re`) | Pattern matching on text | The fast, free rules for bills/medicine/scam signals |
| Claude haiku (via `llm.py`) | The quick, cheap AI model | Classifies the messages the rules can't decide |
| JSON | A strict text format for data | Claude must answer in a shape our code can trust |
| SQLite (`store.py`) | A one-file database | Remembers every routed message for the dashboard/research |
| `dataclass` (`RouteResult`) | A labelled container | Carries type + confidence + why + rule-or-AI |

**Files created or changed**
- `src/router/router.py` — the router: `route_by_rules()`, `_route_by_llm()`, and `route()`.
- `src/core/store.py` — SQLite storage; `save_routed()` logs each message + result.
- `src/bot/handlers.py` — **changed**: after understanding, it now routes, stores, and shows the type.
- `src/bot/messages_hi_en.py` — **changed**: added bilingual type labels + the "This looks like…" line.
- `tests/test_router_rules.py` — 11 tests for the rule layer (no Claude calls).
- `scripts/route_demo.py` — routes 10 example messages so you can see it work.

**What I already verified for you** ✅ 11/11 router-rule tests pass (24/24 with redaction) · full `route()` uses rules when obvious and Claude when not · bad Claude output falls back safely to "normal" without crashing · the database saves and reads back a routed message.

**How to test it yourself**
Run the rule tests:
```bash
cd /Users/apple/security && source venv/bin/activate && python -m pytest tests/test_router_rules.py -q
```
Expect: `11 passed`.

See the whole router working on 10 example messages (uses a little Claude usage for the non-obvious ones):
```bash
cd /Users/apple/security && source venv/bin/activate && python -m scripts.route_demo
```
Expect: a table where bills/medicine/clear-scams show `SOURCE=rule`, and fuzzier ones (greetings, debit alert, appointment) show `SOURCE=llm`, each with a sensible type.

In Telegram, send a message/photo → the bot now also says "This looks like: …".

**Workflow diagram (so far)**
```
 USER ─ text/photo/voice ─► understand (OCR/Whisper/language) ─► redact ─► Message
                                                                              │
                                                                              ▼
                                                        ┌──────── ROUTER (router.py) ────────┐   ← NEW
                                                        │  route_by_rules()  (fast, free)      │   ← NEW
                                                        │     bill? medicine? obvious scam?    │
                                                        │            │ unclear                 │
                                                        │            ▼                          │
                                                        │  Claude haiku -> {type,conf,reason}   │   ← NEW
                                                        └───────────────┬──────────────────────┘
                                                                        ▼
                                                      store.py: save message+result (SQLite)      ← NEW
                                                                        ▼
                                                      bot: "I read ... / This looks like: TYPE"
                                                                        ▼
                               (next: helpers — scam, bill, medicine, fact-check)
```

---

## ✅ Phase 4 complete – explained simply

**What we built**
The first real **helper**: the scam checker. When the router says a message is a scam, this helper studies it and gives a clear **risk colour** — 🟢 okay, 🟡 careful, 🔴 dangerous — with **simple reasons** and **what to do**, always ending with "Report at cybercrime.gov.in or call 1930." It works in two layers: fast rules find concrete danger signs (urgency, threats, fake-looking website addresses, OTP/PIN requests, personal UPI IDs, prize/fee bait, remote-access apps), then Claude (sonnet) gives a careful verdict. The two are combined so that when the rules see something clearly dangerous, the warning is never softened.

**How it works (step by step)**
1. The redacted text comes in (links are already defanged, e.g. `sbi-kyc[.]xyz`).
2. `detect_signals()` lists the danger signs it finds. **We never open links** — only read the domain text.
3. `rule_risk()` turns those signs into a risk level (e.g. a remote-access app → high; two signs → medium).
4. Claude (sonnet) reads the text + the signs and returns JSON: risk, scam type, reasons, what-to-do.
5. `_combine()` takes the **higher** risk when the rules are strong; otherwise trusts Claude. Both are recorded.
6. The bot replies with the colour, the reasons, the steps, and the reporting line — in the user's language.

**Real-life analogy**
It's like a **smoke detector plus a fire officer**. The smoke detector (rules) reacts instantly to obvious danger — smoke, heat, a gas smell — and will always sound if those are present. The fire officer (Claude) looks at the whole scene and gives a considered judgement. You trust the louder of the two: if the detector is blaring, you don't wait. And the helper always hands you the emergency number.

**Technologies used and why**

| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| Regular expressions (`re`) | Pattern matching | Spot urgency/threat/OTP/prize words and fake domains |
| Claude sonnet (via `llm.py`) | The higher-quality AI model | A careful risk verdict + kind, simple advice |
| Risk scale (none<low<medium<high) | A simple ranking | Lets us "take the higher risk" safely |
| `dataclass` (`ScamResult`) | A labelled container | Carries final risk + rule risk + AI risk + reasons |

**Why sonnet here (not haiku):** scam judgement and the wording of advice to a worried elderly user need quality, so the planner uses the stronger model for this step (routing stayed on the cheaper haiku).

**Files created or changed**
- `src/helpers/scam.py` — `detect_signals()`, `rule_risk()`, `_combine()`, `analyze()`.
- `src/bot/messages_hi_en.py` — **changed**: risk headers, the report line, and `scam_reply()`.
- `src/bot/handlers.py` — **changed**: when routed as scam, run `scam.analyze()` and reply with the risk.
- `tests/test_scam_rules.py` — 18 tests for the scam rules (no Claude calls), including false-alarm guards for genuine messages.
- `scripts/scam_demo.py` — runs 5 scam + 5 normal messages so you can see 🔴/🟡/🟢.

**What I already verified for you** ✅ 18/18 scam-rule tests pass (42/42 total) · Checkpoint 4 demo: 5/5 scams 🔴, 5/5 normal 🟢 · "take the higher risk" works · falls back to rules safely when Claude is unavailable (never crashes) · the reply always has the risk emoji and the 1930 reporting line · a clearly normal message stays 🟢.

**How to test it yourself**
Run the scam rule tests:
```bash
cd /Users/apple/security && source venv/bin/activate && python -m pytest tests/test_scam_rules.py -q
```
Expect: `18 passed`.

See the scam helper judge 5 scams and 5 normal messages (uses a little Claude usage — this is the Checkpoint-4 test):
```bash
cd /Users/apple/security && source venv/bin/activate && python -m scripts.scam_demo
```
Expect: the 5 scam lines show 🔴 or 🟡; the 5 normal lines show 🟢.

In Telegram, forward a scam-looking message → the bot now replies with a 🔴/🟡 risk, reasons, what to do, and the reporting line.

**Workflow diagram (so far)**
```
 USER ─ text/photo/voice ─► understand ─► redact ─► Message ─► ROUTER
                                                                  │
                            ┌─────────────────────────────────────┼─────────┐
                            ▼ (scam)                               ▼ (other types)
                 ┌──── SCAM HELPER (scam.py) ────┐          generic "This looks like"
                 │  detect_signals() (rules)      │  ← NEW   (bill/medicine/factcheck
                 │  rule_risk()  🟢🟡🔴           │  ← NEW    helpers come next)
                 │        +                        │
                 │  Claude sonnet verdict (JSON)   │  ← NEW
                 │  _combine(): take higher risk   │  ← NEW
                 └───────────────┬─────────────────┘
                                 ▼
             reply: risk colour + reasons + what to do + "Report: 1930 / cybercrime.gov.in"   ← NEW
   (stored in SQLite along the way)
```

**Lesson learned during the checkpoint (good interview story)**
The first demo run gave two **false alarms** (🟡 on genuine messages):
1. *"Your order will be delivered **today**"* — the urgency rule treated the bare word "today" as pressure. Fix: only deadline phrasings count ("by today", "today itself", "aaj hi").
2. *"Rs 2,000 debited … via UPI"* — Claude said "low" because the prompt never defined the risk levels. Fix: the prompt now spells out what none / low / medium / high mean.
After the fix: 5/5 scams 🔴, 5/5 normal 🟢. Takeaway: **false alarms matter as much as catching scams** — an elderly user who is warned about every bank alert stops trusting the bot.


---

## 🔧 Fix after live testing (Phase 4): speed + false alarms

**What Aditi saw in Telegram:** replies were slow, and almost every message that *sounded* urgent got "🟡 Slightly suspicious".

**Why it happened**
1. **False alarms:** the router sent a message to the scam checker when *any two* signal groups fired — but "urgent / now / today" and "click / update / confirm" are everyday words ("Please confirm today if you are coming for dinner"). The threat list also matched "closed" (school closed) and "fine" (I am fine). Then "low" risk was shown as 🟡.
2. **Slowness:** every Claude call (`claude -p`) takes 5–10 s, and the bot ran it *inside* the message handler, which froze the whole bot — no "typing…", no other messages — until Claude answered.

**What we changed**
| Fix | Where |
|---|---|
| Urgency / click-words only count **together with a real scam sign** (KYC, OTP, prize, fee, remote app, account threat) | `router.py` (`_WEAK_GROUPS`), `scam.py` (`_WEAK_SIGNALS`) |
| "closed" / "fine" removed as threats; only "account closed", "pay fine" count | `router.py`, `scam.py` |
| Claude is told: *"Urgency alone does NOT make a message risky"* | `scam.py` prompt |
| "low" risk shown as 🟢 "Mostly okay — just stay alert" (nothing risky is asked for) | `messages_hi_en.py` |
| Claude runs in a background thread; the user instantly sees "🔍 Checking, please wait…", which is then replaced by the answer | `handlers.py` (`asyncio.to_thread`, `edit_text`) |
| Several messages are handled at once | `main.py` (`concurrent_updates`) |
| Claude Code starts with no tools / MCP / session → ~25% faster per call | `llm.py` |

**Result:** 7/7 urgent-but-genuine messages → 🟢; real scams still 🔴/🟡; 48 tests pass.

**Interview takeaway:** *perceived* speed matters as much as real speed — an instant "Checking…" message makes a 8-second answer feel fine, while silence makes it feel broken. And keyword rules must separate **weak** signals (common in genuine messages) from **strong** ones.

---

## ✅ Phase 5 complete – explained simply

**What we built**
The **bill / letter helper**. When someone sends a bill (a photo or typed text), the bot tells them in simple Hindi + English **what it is, how much to pay, and by when** — and then **reminds them 2 days before and on the due date** at 10 AM. Each reminder has two buttons: **"✅ Paid"** (stops the reminders) and **"⏰ Remind later"** (asks again in 4 hours, never at night).

**How it works (step by step)**
1. The photo is turned into text (OCR, Phase 2) and the router says "bill_or_letter" (Phase 3).
2. **Rules** find every ₹ amount (₹1,850 · Rs. 2,340.50 · 1,23,456 · 1850/-) and every date in Indian formats (05/11/2026 is **5 November**, 05-11-26, 5 Nov 2026, November 5, 2026), and pick the ones labelled "Amount payable" / "Due date" / "देय राशि" / "अंतिम तिथि".
3. **Claude (haiku)** reads the whole text and returns JSON: bill type, amount, due date, what to do.
4. **We check Claude's answer in code:** its amount and date must **actually be written in the bill** — if Claude "invents" a number, we ignore it and use the rule value. Dates must be real (31/02 is rejected); amounts must be positive.
5. The bill is saved in SQLite (`bills`) and the reminder times in `reminders`.
6. Every 30 seconds a background job checks for reminders whose time has come and sends them — skipping bills already marked paid.

**Real-life analogy**
It's like a **helpful neighbour who reads your post**. They read the letter for you ("this is your electricity bill, ₹1,850, pay by 5 November"), write the date on the **calendar on your fridge** (the `reminders` table), and walk past every half hour to check the calendar. If you say "already paid", they cross it out; if you say "later", they come back in the afternoon — never at midnight. And they only tell you what's **written on the letter**; they never make up numbers.

**Technologies used and why**

| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| Regular expressions (`re`) | Pattern matching on text | Find ₹ amounts and Indian-format dates reliably, for free |
| `datetime` + `zoneinfo` | Python's date/time tools with time zones | Real-date checks; reminders at 10 AM **India time** (`Asia/Kolkata`) |
| Claude haiku (via `llm.py`) | The fast AI model | Understands messy OCR text and bill types; writes the simple "what to do" line |
| SQLite tables `bills` + `reminders` | The bot's notebook on disk | Reminders **survive restarts**; Phase 7 (family alerts) and the dashboard will read them |
| python-telegram-bot **JobQueue** (uses **APScheduler**) | A built-in timer that runs a task every N seconds | Checks for due reminders every 30 s |
| Telegram **inline buttons** | Buttons under a message | One tap for "Paid" / "Remind later" — easy for elderly users |

**Why reminders are in our own table, not only in APScheduler:** the planner suggested APScheduler with a SQLite job store. We used APScheduler (through Telegram's JobQueue) only as the **30-second timer**, and kept the reminders themselves in our own `reminders` table. That gives **one source of truth** that survives restarts, is easy to test, and that the family-alert rule ("bill due in 2 days and not paid → alert family", Phase 7) and the dashboard can query directly.

**Safety choices**
- The bot **never takes payments or opens payment links**; every bill reply ends with *"Pay only through the official app, website or office."*
- Claude may only use numbers **written on the bill** (anti-hallucination check).
- Only the person who sent the bill can press its buttons.
- "Remind later" never lands between 9 PM and 8 AM.

**Files created or changed**
- `src/helpers/bill.py` — **new**: amount/date rules, Claude prompt, validation, `analyze()`.
- `src/scheduler/reminders.py` — **new**: plan reminder times, save them, send due reminders, the Paid/Later buttons.
- `src/core/store.py` — **changed**: `bills` and `reminders` tables + helper functions.
- `src/core/config.py`, `.env.example` — **changed**: `TIMEZONE`, `REMINDER_HOUR`, `REMIND_LATER_HOURS`.
- `src/bot/handlers.py` — **changed**: bills go to the bill helper; button handler; `/testreminder`; the 30-second reminder job; long OCR echo is shortened.
- `src/bot/messages_hi_en.py` — **changed**: bill replies, reminder text, ₹ with Indian grouping (₹1,23,456).
- `src/router/router.py` — **changed**: bank debit/credit alerts are "normal", not bills.
- `requirements.txt` — **changed**: `python-telegram-bot[job-queue]`, `APScheduler==3.10.4`.
- `tests/test_bill_parse.py` (18 tests) and `tests/test_reminders.py` (7 tests) — **new**, no Claude calls.

**What I already verified for you** ✅ 76/76 tests pass · 3 bill-style texts (electricity, credit card, Hindi electricity) → correct amount, due date and type, with the **total** (not minimum) credit-card amount · a bank debit alert is now "normal" · reminder sent once and not repeated · "Paid" stops reminders · "Remind later" moves to 9 AM when it would land at night · another user can't press your buttons · a rendered bill image → OCR → ₹1,850, due 5 Nov 2026.

**How to test it yourself**
Run the bill and reminder tests:
```bash
cd /Users/apple/security && source venv/bin/activate && python -m pytest tests/test_bill_parse.py tests/test_reminders.py -q
```
Expect: `25 passed`.

Start the bot:
```bash
cd /Users/apple/security && source venv/bin/activate && python -m src.bot.main
```
Then in Telegram:
1. Send a **real bill photo** (names/account numbers blacked out). Expect: type, amount, due date, "I'll remind you on …", and the two buttons.
2. Send `/testreminder`. Expect: within about 1–1.5 minutes, a reminder with the two buttons arrives.
3. Tap **⏰ Remind later** → "OK, I'll remind you again at …". Tap **✅ Paid** on another → "marked as paid".

**Workflow diagram (so far)**
```
 USER ─ text/photo/voice ─► understand (OCR / speech) ─► redact ─► Message ─► ROUTER
                                                                               │
          ┌──────────────────────────────┬─────────────────────────────────────┼──────────────┐
          ▼ (scam)                       ▼ (bill_or_letter)                     ▼ (other types)
   SCAM HELPER                   BILL HELPER (bill.py)              ← NEW     "This looks like…"
   rules + Claude sonnet         rules: ₹ amounts + Indian dates    ← NEW     (medicine, fact-check
   🟢🟡🔴 + 1930 line             Claude haiku JSON                  ← NEW      come next)
                                 check: Claude's numbers in text?   ← NEW
                                          │
                                          ▼
                                 SQLite: bills + reminders          ← NEW
                                          │
                          every 30 s: JobQueue (APScheduler)        ← NEW
                                          ▼
                          ⏰ Reminder  [✅ Paid] [⏰ Remind later]   ← NEW
```

---

## 🔧 Fix after live testing (Phase 5): conversation, receipts, less noise

**What Aditi saw in Telegram**
1. She sent a **restaurant receipt** (already paid). The bot treated it like an unpaid bill and added a hint containing *"Electricity bill Rs 1850 due 05/11/2026"* — confusing, unrelated information.
2. She then typed *"Why are you giving me extra information"* — and the bot "checked" it like a forwarded message (*"This looks like: a normal message"*) instead of answering her.
3. Every reply repeated her own text back ("I read: …").

**What we changed**
| Fix | How | Where |
|---|---|---|
| The bot can **talk** | New route type **`chat`**: greetings / thanks / "ok" are caught by rules instantly; questions, follow-ups and complaints are recognised by Claude, which is now told **what the bot said just before** | `router.py` |
| Answers follow-ups | New **chat helper**: Claude haiku gets the last few turns, replies in 1–3 short sentences in the user's language | `src/helpers/chat.py` |
| Chat keeps the safety rules | Prompt repeats them: never OTP/links/payments; "already shared OTP" → *call 1930 and your bank now*; no medicine doses; no self-made fact-check verdicts | `chat.py` |
| "I got this message…, is it true?" is still **checked**, not chatted | Router rule: a described/pasted *received* message is classified by that message | `router.py` |
| Forwarded messages are **always checked** | Telegram's `forward_origin` → `is_forwarded`; never routed to chat | `message.py`, `handlers.py`, `router.py` |
| Receipts | New doc type **`receipt`** → *"This is a receipt (already paid) — ₹484. Nothing to do."*; no reminders; reads "Sub Total" / "Grand Total" | `bill.py`, `messages_hi_en.py` |
| No confusing example | Missing due date → just *"No due date found, so no reminder was set."* | `messages_hi_en.py` |
| Less noise | "I read: …" only for **voice notes** (to confirm what was heard) — not for typed text or messy photo OCR | `handlers.py` |

**Verified with a real 10-message conversation:** greeting → SBI scam 🔴 → "why is it a scam?" (answered from the previous check) → "what should I do now?" → "I already shared the OTP" (→ call 1930 + bank now) → receipt (→ nothing to do) → complaint (→ apology) → "Who are you?" → Hinglish KBC lottery question (→ checked as scam 🔴, advice in Hinglish) → "thanks beta" (→ friendly Hinglish reply). 87 tests pass.

**Interview takeaway:** a safety assistant must first understand **intent** — *"is the user asking me to check something, or talking to me?"* — before it decides **what kind of content** it is. And conversational replies must carry the **same safety rules** as the checks, or a friendly chat could undo a scam warning.

---

## 🔧 Fix after live testing: slow "hi", misread receipt photos → hybrid OCR with masking

**What Aditi saw:** "hi" took ~7 s. A receipt photo was first answered as if she had said "thank you", then read with the wrong amount.

**Why**
1. "hi" was recognised by a rule — but the reply was still written by Claude (one ~5–7 s call).
2. Tesseract only read **"Thankyou"** (the receipt footer) from the first photo, and the router treated that as chat.
3. On the next photo Tesseract misread *"Sub Total 464.00"* as *"454. 00"* and missed *"Grand Total 487.00"*. Causes: a fixed black/white threshold erased faint thermal print, Hindi+English mode added junk on an English receipt, and the receipt was **tilted** on a busy background.

**What we changed**
| Fix | Where |
|---|---|
| "hi / thanks / ok / bye" → **instant fixed replies**, no Claude call (7 s → under 1 s) | `router.simple_chat_kind`, `messages_hi_en.SIMPLE_CHAT`, `handlers.py` |
| A **photo is never chat** | `router.route` |
| Photo + bill/receipt words + money number ("487.00") → bill **by rule** (saves one Claude call) | `router.py` (`_MONEY_NUMBER`, `_RECEIPT_WORDS` — photos only) |
| Better Tesseract: grayscale + contrast stretch (no fixed threshold), tries English and English+Hindi, keeps the more confident | `ocr.py` |
| **Hybrid OCR (Aditi's choice):** if Tesseract's confidence < 85, Claude reads the photo — but only a copy with **personal data blacked out** | `ocr.py`, `llm.ask_claude_image` |
| Claude reads the image with **no tools at all** (image sent through stdin), so text printed in a photo can't make it do anything | `llm.py` |
| Switch: `VISION_OCR=off` in `.env` → Tesseract only, fully offline | `config.py`, `.env.example` |

**How the masking works:** Tesseract returns every word with its position. We black out words that look personal — 6+ digit numbers (phone, account, consumer, PIN; but **not** dates or amounts like 487.00), runs of 4-digit groups (Aadhaar / card), emails and UPI IDs, PAN, and everything after "Name:", "Address:", "Mr.", "नाम", "पता". Claude is also told to write `[NAME]`, `[ADDRESS]`, `[NUMBER]` for any personal detail, and its text goes through `redact.py` again.

**Honest limitation:** masking only hides what Tesseract can find. If Tesseract can't read a number at all (it happened with the shop's phone number on the most tilted photo), that number is still visible in the image Claude sees — Claude then replaces it with `[NUMBER]` in its text. For the PhD/golden set, keep blacking out personal data by hand before photos are collected.

**Results on Aditi's 3 real receipt photos:** before → "Thankyou" / ₹454 / missing total; after → **all 3: "receipt (already paid) — ₹487"** (~12 s per photo). A clean scanned bill stays fully offline (Tesseract confidence 95). 96 tests pass.

**Interview takeaway:** *confidence scores are a routing signal* — use the cheap, private tool when it's sure, and escalate to the stronger tool only when it isn't, after removing what the stronger tool doesn't need to see (**data minimisation**).

---

## 🔧 Fix after live testing: ice-cream receipt → "medicine", and corrections

**What Aditi saw:** an ice-cream **tax invoice** photo was answered as a **medicine**; her reply *"It's the icecream bill"* was then treated as a brand-new bill.

**Why:** the medicine rule fired on any photo with a dose-like unit — and *"MOCHA BROWNIE FUDGE **150 ML** SCOOP"* matched `ml`. And the bot had no idea that a short reply can be **about the previous item**.

**What we changed**
| Fix | Where |
|---|---|
| Receipt/bill photo rule runs **before** the medicine rule | `router.py` |
| Medicine needs real evidence: **mg / mcg / IU**, or tablet / capsule / syrup / IP / USP. Not `ml`, `g`, "cream" (ice cream!) or "cap" | `router.py` (`_DOSAGE`, `_MED_WORDS`) |
| The router sees the start of the user's **previous item** and returns `about_previous` when the user corrects it (*"it's a bill"*, *"yeh dawai nahi hai"*) or asks *"analyse it"* → the bot **re-checks that item** as the corrected type and says *"OK, I checked your previous item again"* | `router.py`, `handlers.py` (`last_item`, `_dispatch`) |
| Only typed/spoken messages can be "about the previous item"; photos and forwards are always new content | `router.route` |

**Verified:** ice-cream photo → *receipt (already paid) — ₹126*; *"It's the icecream bill"* and *"Analyse it"* → previous photo re-checked → ₹126; *"Who made you?"* → normal chat. 102 tests pass.

---

## ✅ Phase 6 complete – explained simply

**What we built**
The **medicine helper**. The user (from Phase 7: their family) enters each medicine with the **doctor-given times** (`/addmed Amlodipine 5mg 08:00 20:00`). At each time the bot sends a reminder with a **"✅ Taken"** button; if it isn't tapped within **30 minutes**, the dose is recorded as **missed** (Phase 7 will alert the family). When the user sends a photo of a medicine strip, the bot reads **only what the label says** and tells them whether it's **in their list** — or warns *"This medicine isn't in your list. Please ask your family or doctor."* It **never** suggests medicines or doses, and every medicine reply ends with *"For any medical question, ask your doctor."*

**How it works (step by step)**
1. `/addmed` splits the text into a name and times ("08:00", "8am", "8:30 pm"); a bare number like the "650" in "Dolo 650" is not a time.
2. Every 30 seconds a background job creates **today's doses**, sends the ones that are due, and closes the ones whose 30 minutes have passed:
   - reminder was sent, no ✅ → **missed** (and a gentle "if you took it, tap ✅");
   - the bot was switched off at dose time → **not_sent** (not the user's fault, so not counted as missed);
   - ✅ tapped late → **taken_late**.
3. A medicine **photo** → OCR (hybrid, Phase 5 fix) → Claude haiku extracts brand, generic name, strength, purpose **from the label text** → we **keep only values actually found on the label** (fuzzy match with rapidfuzz). If Claude adds "for high blood pressure" but the label doesn't say it, it is dropped.
4. The label is matched to the saved list by name (fuzzy); a **different strength** (e.g. 10 mg strip vs 5 mg in the list) gets a warning to check with family/doctor.

**Real-life analogy**
It's like a **pill organiser with a careful pharmacist's assistant**. The family fills the organiser (the schedule); the assistant rings a bell at each time and ticks the box when you say "taken" — and writes "missed" if you didn't. If you show the assistant a strip, they **read the label out loud** and check it against the organiser, but they never tell you what to take — "ask your doctor".

**Technologies used and why**

| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| SQLite tables `medicines` + `doses` | The bot's notebook | Schedules and dose history survive restarts; Phase 7 alerts + dashboard adherence chart read them |
| python-telegram-bot JobQueue (APScheduler) | A timer that runs a task every N seconds | Create / send / close doses every 30 s |
| Inline "✅ Taken" button | A button under a message | One tap — easy for elderly users |
| Claude haiku (via `llm.py`) | The fast AI model | Reads messy label text into brand / generic / strength |
| **rapidfuzz** | Measures how similar two texts are | Checks Claude's values really appear on the label; matches "Amlong / Amlodipine" to "Amlodipine 5mg" in the list despite OCR typos |
| `UNIQUE (med_id, scheduled_at)` in SQLite | A rule that forbids duplicate rows | The 30-second job can run forever without creating the same dose twice |

**Safety choices**
- Only the **doctor-given times** entered by the user/family are used; the bot never chooses doses.
- Claude may only report what's **printed on the label**; invented purposes/names are dropped.
- Unknown strip → "not in your list, ask your family or doctor"; strength mismatch → warning.
- Every medicine reply: *"For any medical question, ask your doctor."*
- Only the owner can tap a dose's ✅ button.

**Files created or changed**
- `src/helpers/medicine.py` — **new**: `/addmed` parsing, label reading + validation, matching to the list.
- `src/scheduler/medicine_reminders.py` — **new**: daily doses, reminders, missed / not_sent / taken_late.
- `src/core/store.py` — **changed**: `medicines` and `doses` tables + helpers (incl. `dose_counts` for the dashboard).
- `src/bot/handlers.py` — **changed**: `/addmed`, `/meds`, `/delmed`, `/testdose`, ✅ button, medicine photos → helper, dose job.
- `src/bot/messages_hi_en.py` — **changed**: medicine replies, reminders, doctor line, `/help` mentions `/addmed`.
- `src/core/config.py`, `.env.example` — `DOSE_MISS_MINUTES=30`.
- `src/router/router.py` — **changed** (fix before Phase 6): medicine needs mg/mcg/IU or tablet/capsule words; receipts are checked first; corrections re-check the previous item.
- `tests/test_medicine.py` (15 tests) — **new**, no Claude calls.

**What I already verified for you** ✅ 117/117 tests pass · `/addmed` + `/meds` work · a rendered Amlong 5 mg label → "in your list: Amlodipine 5mg" · a Dolo-650 label → "isn't in your list" · dose reminder → no tap → **missed** + gentle note → late ✅ → **taken_late** · a dose while the bot was off → **not_sent**.

**How to test it yourself**
```bash
cd /Users/apple/security && source venv/bin/activate && python -m pytest tests/test_medicine.py -q
```
Expect: `15 passed`.

Start the bot:
```bash
cd /Users/apple/security && source venv/bin/activate && python -m src.bot.main
```
Then in Telegram:
1. `/addmed <a medicine you have> <strength> 08:00 20:00`, then `/meds`.
2. Send a **real strip photo** of that medicine → "This is in your list". Send another strip → "isn't in your list".
3. `/testdose` → a reminder in ~1 min. **Don't tap** → ~2 min later: "I didn't get a ✅…" (recorded as missed). Then tap ✅ → "noted as taken".

**Workflow diagram (so far)**
```
 USER ─ text/photo/voice ─► understand (hybrid OCR / speech) ─► redact ─► Message ─► ROUTER
                                                                                     │ (+ chat, corrections)
     ┌──────────────┬───────────────────────┬───────────────────────────────┬────────┴─────┐
     ▼ scam          ▼ bill_or_letter        ▼ medicine            ← NEW     ▼ chat          ▼ other
  SCAM HELPER     BILL HELPER             MEDICINE HELPER        ← NEW   CHAT HELPER   "looks like…"
  🟢🟡🔴           amount + due date       label → brand/generic/strength
                  ⏰ bill reminders        (only what's ON the label)    ← NEW
                                          match to /addmed list          ← NEW
                         │                        │
                         ▼                        ▼
               SQLite: bills, reminders   SQLite: medicines, doses       ← NEW
                         │                        │
                         └──── JobQueue every 30 s ┘
                                     ▼
          ⏰ bill reminder [Paid][Later]     💊 dose reminder [✅ Taken]   ← NEW
                                                  │ no ✅ in 30 min
                                                  ▼
                                          dose = MISSED  → (Phase 7: alert family)
```

---

## 🔧 Fix after live testing (Phase 6): guided /addmed, /med, command menu

**What Aditi saw:** `/addmed` answered with *"/addmed Amlodipine 5mg 08:00 20:00"* — a medicine she never added (it was only a format example, but it looked like the bot had added it). `/med` (instead of `/meds`) gave **no reply at all**.

**Why:** `/addmed` needed the exact format `name + HH:MM times` in one line, and without it the bot just showed an example. Telegram commands we didn't register were silently ignored.

**What we changed**
| Fix | Where |
|---|---|
| **Guided `/addmed`**: the bot asks *"Which medicine?"* then *"At what times did the doctor say?"*; the user's next message is the answer. One-line `/addmed Dolo 650 9am 9pm` still works. The flow expires after 10 minutes; `/cancel` stops it | `handlers.py` (`_addmed_step`, `_continue_addmed`, `cancel`) |
| Times the way people say them: *"subah 8", "shaam 7", "raat 9", "dopahar 12", "सुबह 8 बजे", "8 am"* — and the bot shows times back as **9:00 AM / 9:00 PM** | `medicine.parse_addmed`, `messages_hi_en._ampm` |
| No example medicine names in replies | `messages_hi_en.py` |
| Mistyped commands: `/med`, `/medicine`, `/dawai` → `/meds`; `/add` → `/addmed`; anything else → *"I don't know that command"* + the command list | `handlers.unknown_command` |
| Telegram **"/" menu** with the commands, so users tap instead of type | `main.py` (`set_my_commands`) |
| Every medicine reply says what to do next (*Add another: /addmed · Your list: /meds*) | `messages_hi_en.py` |

**Interview takeaway:** for elderly users, a **command with a strict format is a usability bug**. A short guided conversation ("Which medicine?" → "At what times?") and accepting the way people actually speak ("subah 8") matter more than clever AI.

---

## ➕ Phase 6 addition: read the doctor's PRESCRIPTION → medicine schedule

**What Aditi asked for:** instead of typing each medicine, send a photo of the **doctor's prescription** and let the bot work out the medicines and times.

**How it works (step by step)**
1. Send a prescription photo — after `/addmed` ("Send a photo of the doctor's prescription…") or any time.
2. Hybrid OCR reads it. Handwriting is usually unclear for Tesseract, so Claude reads a **masked copy**: patient name, age, phone etc. are blacked out first (we added "Patient:", "Pt.", "मरीज़", "रोगी" as name labels).
3. The router spots a prescription by **doctor's notation** (`1-0-1`, `OD/BD/TDS/QID/HS/SOS`, `Rx`, `Dr.`, `Reg. No`, `x 5 days`, `after food`). Receipt check runs first (a pharmacy bill stays a bill), then prescription, then medicine strip.
4. Claude **only lists** each medicine and the notation the doctor wrote. **Code** converts the notation to clock times — the same rule every time:

| Doctor wrote | Means | Reminders |
|---|---|---|
| `1-0-1` | morning – afternoon – night | 8:00 AM, 9:00 PM |
| `1-1-1-1` | morning, afternoon, evening, night | 8 AM, 2 PM, 6 PM, 9 PM |
| `OD` / `BD` / `TDS` / `QID` | once / twice / 3× / 4× a day | 8 AM · 8 AM + 9 PM · + 2 PM · + 6 PM |
| `HS` | at bedtime | 10:00 PM |
| `SOS` / `PRN` | only when needed | **no reminder** |
| `x 5 days` | a course | reminders stop after the 5th day |

   (Clock times are configurable: `DOSE_SLOT_TIMES` in `.env`.)
5. Every medicine name must really appear in the prescription text (an "invented" medicine is dropped).
6. The bot shows the list and asks the user to **check it against the prescription (or with family/chemist)**: **✅ Save / ❌ Cancel**. Nothing is saved before ✅.
7. Privacy: the prescription text is **not stored** in the database — only `[prescription photo]`, plus the medicines the user saved.

**Analogy:** like a chemist reading your doctor's slip and writing the times on your pill box — but showing you what they wrote before you rely on it, and never changing what the doctor said.

**Files:** `src/helpers/prescription.py` (**new**), `router.py` (prescription type + rule), `handlers.py` (Save/Cancel buttons, photos inside `/addmed`, prescription text not stored), `store.py` (`end_date` for courses, auto-added to older databases), `medicine_reminders.py` (stop after the course), `ocr.py` (handwriting + patient-name masking), `messages_hi_en.py`, `config.py` (`DOSE_SLOT_TIMES`), `tests/test_prescription.py` (12 tests).

**Verified:** a handwriting-style prescription (rendered, tilted) → Dolo 650 (8 AM + 9 PM, until 6 Nov), Pantop 40 (8 AM), Amlong 5 (9 PM), Cetirizine 10 (SOS, no reminder) → ✅ Save → `/meds` shows the three; ❌ Cancel saves nothing; patient name/age/phone blacked out before Claude; database stores `[prescription photo]` only. 135 tests pass.

**Interview takeaway:** let the AI do the part it's good at (reading messy handwriting), but keep **safety-critical conversion in plain code** (notation → times), and keep a **human confirmation step** before anything affects someone's medication.

---

## 🔧 Fix after live testing: prescription accuracy + corrections ("recommendations")

**What Aditi saw:** a real handwritten prescription was read inaccurately, and her correction *"The last medicine is 3 times a day"* wasn't applied — the bot re-read the photo as a single medicine strip instead.

**Why**
1. The photo was transcribed by **haiku** (fast, smaller); on hard handwriting it guessed names and timings, and the lines it marked `[unclear]` were **not shown** to the user.
2. There was no way to correct the list before saving.
3. While checking, we found Claude's answers were **cached in the database — including the prescription transcription**, against the planner's "don't store prescriptions" rule.

**What we changed**
| Fix | Where |
|---|---|
| Prescriptions are read **directly from the masked photo by sonnet** (the stronger model), in one step, with an **"unclear" flag per line** — shown as *⚠️ not sure, please check*. Haiku on text stays as a fallback. Guesses in brackets ("probably …") are stripped. | `prescription.read_image`, `ocr.masked_copy`, `handlers._handle_prescription` |
| While a list waits for ✅ Save, the user can **correct it in their own words**: *"the last one is 3 times a day"*, *"Rifaxyl once a day after lunch"*, *"remove the second one"*, *"add Dolo 650 at night for 3 days"*, *"yes Metrogyl is correct"* (confirm → removes ⚠️). The bot acknowledges the change and shows the updated list. | `prescription.apply_edit`, `handlers._continue_rx`, `messages.rx_updated` |
| Claude only **interprets** the correction; **code** applies it and checks it (valid line number, valid times). Timing priority: typed clock time ("1:30 pm") > part of day ("after lunch" = afternoon) > doctor's notation (OD/1-0-1). | `apply_edit` |
| A request that isn't a correction but **medical advice** (*"should I take 2 tablets if the pain is bad?"*) gets a **polite correcting reply** — *ask your doctor* — and the list is left unchanged. | `apply_edit` → `refused`, `messages.rx_refused` |
| Every ✅ Save button carries a fresh token, so an old message's button can't save a list that has since been corrected. | `handlers._rx_keyboard` |
| **No caching** of photo readings, prescriptions or correction prompts (`cache=False`); the 5 cached photo readings already in `saathi.db` were deleted. | `llm.ask_claude(cache=…)`, `llm.ask_claude_image` |

**Verified on the real prescription:** read with ⚠️ on unsure lines; *"The last medicine is 3 times a day"* → applied; *"Yes Metrogyl is correct"* → confirmed (⚠️ removed); *"Rifaxyl is actually once a day after lunch"* → 2:00 PM; *"Should I take 2 tablets…"* → refused kindly, list unchanged; *"hi"* → instant greeting; ✅ Save → reminders set. 146 tests pass.

**Trade-off:** sonnet uses more of the Claude Pro allowance than haiku, but only for prescription photos (rare), where accuracy matters most.

**Interview takeaway:** in a safety-critical flow, **show uncertainty** (⚠️ per line), give the user an easy way to **correct** in natural language, let **code** — not the model — apply the change, and treat "advice" requests differently from "corrections".

---

## 🔧 Fix after live testing: "can't read the prescription" was really "Claude unavailable"

**What Aditi saw:** the bot suddenly said it couldn't read the prescription at all.

**Why:** every Claude call after 16:57 failed (the Claude account had hit its limit / its login had expired — Aditi then logged in again with `/login`). Without Claude, photo reading and prescription reading return nothing — and the bot showed *"I couldn't read the medicines"*, which blamed the photo instead of the real cause. After the new login the same photo was read correctly again.

**What we changed**
| Fix | Where |
|---|---|
| The Claude wrapper remembers **why** the last call failed: `limit` (usage limit), `auth` (logged out / invalid key) or `error` — and prints it in the terminal (`Claude call failed (limit): …`) | `llm._failure_kind`, `llm._note_failure`, `llm.unavailable()` |
| Limit / logged-out errors are **not retried** (retrying can't help) | `llm._call_claude_code` |
| Users get an honest message: *"My AI helper has reached its usage limit for now. Please send this again a bit later."* / *"…isn't connected right now (login needed). Please tell the person who runs this bot."* — instead of "couldn't read" or a fake "this looks normal" | `messages.AI_UNAVAILABLE`, `handlers._ai_down` |
| `tests/test_llm_failures.py` (6 tests, subprocess faked) | |

**Interview takeaway:** **error messages must name the real cause.** "I couldn't read your photo" sends the user off retaking photos; "my AI helper is at its limit, try later" tells them exactly what to do. (Planner rule 1.4 asked for this; the first version only did it silently.)

---

## ➕ Automatic free backup: Ollama (local AI) when Claude is at its limit

**Why:** the bot shares Aditi's Claude Pro allowance (including her Claude Code sessions). When it ran out, everything that needed AI stopped. Planner rule 1.4 already suggested an Ollama fallback; now it's **automatic**.

**How it works**
1. Every AI request still goes to **Claude first**.
2. If Claude fails (usage limit, logged out, error), the **same question** goes to **Ollama**, a free AI model running **on the Mac itself** (`qwen2.5:3b`, ~1.9 GB: fast on an M1, understands Hindi/Hinglish, and Ollama's **JSON mode** keeps its answers in the format our code expects).
3. After a **usage limit / logout**, Claude is **paused for 15 minutes** (`CLAUDE_PAUSE_MINUTES`) — otherwise every message would first wait seconds for a failing Claude call. After the pause, Claude is tried again automatically.
4. **Photos** still need Claude (the small local model reads text only): during a pause, photos use offline Tesseract, and prescriptions get the honest "AI helper at its limit, try later" message.
5. Backup answers are cached under their own key, so once Claude is back, it answers fresh.

**Analogy:** like a shop with a senior pharmacist (Claude) and a trainee (Ollama). When the senior is on a break, the trainee keeps the counter open for simple questions, but anything tricky (handwritten prescriptions) waits until the senior is back.

**Technologies**
| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| **Ollama** | A program that runs AI models on your own computer | Free, offline, private; no usage limit |
| **qwen2.5:3b** | A small (3-billion-parameter) multilingual AI model | Fits the free disk space; quick on Apple Silicon; handles Hindi |
| `brew services` | Starts a program automatically in the background | Ollama is always ready when the bot needs it |
| Circuit breaker (pause) | Stop calling a service that's down, retry later | Avoids slow failing calls on every message |

**Setup commands (already done on this Mac)**
```bash
brew install ollama
brew services start ollama
ollama pull qwen2.5:3b
```
`.env`: `OLLAMA_FALLBACK=on`, `OLLAMA_MODEL=qwen2.5:3b`, `CLAUDE_PAUSE_MINUTES=15`.

**Files:** `src/core/llm.py` (`_call_ollama` with JSON mode, automatic backup, `claude_paused()`), `src/core/config.py`, `.env.example`, `tests/test_llm_failures.py` (+4 tests), `tests/conftest.py` (**new**: tests never reach a real AI).

**Trade-off (be honest in interviews):** a 3B local model is clearly weaker than Claude — explanations are plainer and classification is less reliable — so it's a **backup to keep the bot useful**, not a replacement. The rules-first design means the most important safety checks (obvious scams, reminders, missed doses) don't depend on any AI at all.

**Guard rails added after testing the backup honestly** (Claude paused on purpose):

| Backup's mistake | Guard rail (also helps when Claude is fine) | Where |
|---|---|---|
| *"why is it a scam?"* was checked **as a message** → 🟢 "Looks okay" (dangerous) | A short question right after the bot's answer (*why / what should I do / kyun / kya karun*), with no link/phone in it, is **chat by rule** | `router.is_followup` |
| KBC "25 lakh jeete" → "possibly fake news" | **Prize/lottery + big amount (lakh/crore/₹) = scam by rule**; Hinglish "jeete/jeeta" added | `router.py` (`_BIG_MONEY`) |
| Scam reasons were codes ("threat", "urgency") | Reasons must be sentences; otherwise the rules' plain-language reasons are shown | `scam.analyze` |
| — | While Claude is paused, the backup may only **raise** a scam risk, never lower it | `scam.analyze` |
| Amazon delivery → "bill or letter" | No amount and no due date → not shown as a bill | `handlers._dispatch` |
| Chat reply gave a **phone number from memory** ("SBI customer care 1800-…") | **AI replies may not contain phone numbers or websites** except 1930 / cybercrime.gov.in — replaced with "the number printed on your bank card / passbook" (in the prompt **and** enforced in code) | `redact.remove_unverified_contacts`, `chat.py`, `scam.py` |
| — | While paused, AI replies end with *"My main AI helper is resting; this is a simpler check. If unsure, ask your family."* | `messages.BACKUP_NOTE` |

**After the guard rails (backup only):** SBI scam 🔴 with plain reasons · "why is it a scam?" → a sensible chat answer pointing to 1930 · KBC lottery 🔴 · Amazon delivery → normal. Backup replies take ~1–2 s. 165 tests pass.

**Interview takeaway:** a weaker fallback model is only safe inside **guard rails written in code**: rules decide the dangerous cases, the model can only make warnings stronger, and anything it could get dangerously wrong (phone numbers, websites) is filtered out.

---

## 🔧 Fix: prescription sent without /addmed → only the 1st medicine was read

**Why:** the prescription rule needed two different kinds of signs (`1-0-1`, `Rx`, `Dr.`, `x 5 days`…). Aditi's real prescription only had `1 BD` / `1 TDS` lines, so Claude decided — classifying it as **"medicine"** (a single strip), and the strip reader reads exactly **one** medicine.

**Fix:** a photo with **several medicines** (two or more `Tab / Cap / Syp / Inj` lines) or **several dosing codes** (`BD`, `OD`, `TDS`…) is a prescription by rule (`router.looks_like_prescription`); Claude's definitions now say "medicine = ONE strip; a LIST of medicines = prescription"; and a safety net in the handler switches any multi-medicine "medicine" to the prescription reader. Verified with the real photo: all 4 medicines listed. 167 tests pass.

---

## ✅ Phase 7 complete – explained simply

**What we built**
**Family linking and alert policy v1.** The elderly user types `/family` and gets a **6-digit code**; a family member types `/join <code> Papa` in the same bot; the elderly user is asked **"Aditi wants to get alerts about you. ✅ Allow / ❌ Don't allow"** — nothing is shared without ✅. After that, the family member gets a short alert **only when it really matters**: a high-risk scam, an unsure medium-risk scam, a missed medicine, or an unpaid bill due within 2 days. **Every decision — alert or not — is logged with its reason**, which becomes data for the PhD research on *learning* when to involve family.

**How it works (step by step)**
1. `/family` → a code made with Python's `secrets` (not guessable like `random`), valid 24 h. Wrong codes are limited to 5 per hour, so nobody can try all 1,000,000.
2. `/join 926914 Papa` → a **pending** link → the elderly user gets the Allow / Don't-allow buttons (consent) → approved links only.
3. Whenever something happens, the **alert policy** (plain rules, no AI) decides:

| Event | Alert family? | Reason logged (example) |
|---|---|---|
| scam, risk high | ✅ | "high risk scam" |
| scam, risk medium, confidence < 0.6 | ✅ | "medium risk with low confidence (0.45 < 0.6)" |
| scam, risk medium, confident | ❌ | "medium risk, confident (0.80 >= 0.6): user was warned" |
| missed dose | ✅ | "missed dose" |
| unpaid bill due within 2 days (checked after the user's own 10 AM reminder) | ✅ once | "unpaid bill due in 1 day(s) (within 2 days)" |
| fake news | ❌ unless opted in | "fake news: explained to the user only (default)" |
| alert wanted but nobody linked | ❌ | "… — but no family member is linked" |

4. The notifier sends the alert to every **approved** member, e.g. *"Papa received a likely bank/KYC scam (high risk). They were told not to click or share anything. You may want to call them."* — and tells the elderly user *"I've also let your family know."* (transparency).
5. Each family can change its rules: `/alerts fake_news on`, `/alerts bill_due_days 3` (stored as JSON in SQLite).

**Real-life analogy**
Like giving a trusted neighbour a **spare key with rules**: you decide who gets it (code + your "yes"), and they're only called for real emergencies (smoke alarm, a missed medicine, an overdue bill) — not every time the doorbell rings. And a notebook by the door records every time the neighbour was or wasn't called, and why.

**Technologies used and why**
| Technology | What it is (simple words) | Why we used it here |
|---|---|---|
| `secrets` module | Python's tool for unguessable random numbers | Family codes can't be predicted |
| SQLite tables `families`, `family_links`, `alerts` | The bot's notebook | Links survive restarts; every decision is stored for research and the dashboard |
| JSON settings per family | Text that stores a small dictionary | Each family can switch rules on/off without code changes |
| Telegram inline buttons | Buttons under a message | One-tap consent: Allow / Don't allow |
| JobQueue (every 10 min) | Background timer | Checks unpaid bills due soon |
| pytest | Automatic checks | Every policy rule has a test (planner requirement) |

**Safety & privacy choices**
- Consent twice: the `/start` consent already says family may get alerts, and each link needs the elderly user's ✅.
- Alerts never include the message text or personal numbers — just what kind of problem it was.
- Alerts say "they", never a guessed gender.
- Either side can stop a link: `/unlink 1`.
- Only the elderly user can change their alert settings.

**Files created or changed**
- `src/family/alert_policy.py` — **new**: the v1 rules + per-family settings.
- `src/family/linking.py` — **new**: codes, `/join` checks, guessing limit.
- `src/family/notifier.py` — **new**: policy → log decision → send to approved members.
- `src/core/store.py` — **changed**: `families`, `family_links`, `alerts` tables.
- `src/bot/handlers.py` — **changed**: `/family`, `/join`, `/unlink`, `/alerts`, Allow/Deny buttons, scam → family alert.
- `src/scheduler/medicine_reminders.py` — **changed**: missed dose → family alert.
- `src/scheduler/reminders.py` — **changed**: unpaid bill due soon → family alert (once).
- `src/bot/messages_hi_en.py`, `src/bot/main.py` — alert texts, `/family` in the menu and `/help`.
- `tests/test_alert_policy.py` — **new**, 17 tests (every rule, linking, logging).
- Also: `router.looks_like_prescription` fix (prescription without `/addmed` read only one medicine).

**What I already verified for you** ✅ 184/184 tests pass · two-person simulation: `/family` → `/join … Papa` → Allow → forwarded SBI scam → Ramesh 🔴 + "I've let your family know", Aditi gets the scam alert · normal message → no alert · missed dose → Aditi alerted · bill due tomorrow → Aditi alerted once · decision log has the reasons.

**How to test it yourself (Checkpoint 7, needs 2 Telegram accounts)**
```bash
cd /Users/apple/security && source venv/bin/activate && python -m pytest tests/test_alert_policy.py -q
```
Expect: `17 passed`.

```bash
cd /Users/apple/security && source venv/bin/activate && python -m src.bot.main
```
1. **Parent phone:** `/start` → `/agree` → `/family` → note the code.
2. **Child phone:** open the same bot → `/join <code> Papa`.
3. **Parent phone:** tap **✅ Allow**.
4. **Parent:** forward a scam message → 🔴 + "I've let your family know"; **child** gets the alert.
5. **Parent:** `/testdose` → don't tap ✅ → ~3 min later the **child** gets "hasn't confirmed their medicine".
6. **Parent:** a normal message → the child gets **nothing**.
7. See the decision log:
```bash
cd /Users/apple/security && sqlite3 -header saathi.db "select kind, decision, reason, sent_to from alerts"
```

**Full system diagram (end of Day 1)**
```
                       ┌──────────── ELDERLY USER (Telegram) ────────────┐
                       │ text · photo · voice · /addmed · /family · ✅    │
                       └───────────────────────┬──────────────────────────┘
                                               ▼
          UNDERSTAND: hybrid OCR (Tesseract → masked photo → Claude) · Whisper · language
                                               ▼
                         REDACT (phone, account, Aadhaar, PAN, card, OTP, UPI)
                                               ▼
     ROUTER: rules first (scam / bill / receipt / prescription / medicine / chat / follow-up)
             → Claude haiku for unclear cases  (→ Ollama backup if Claude is at its limit)
          ┌───────────┬────────────┬──────────────┬───────────────┬────────────┐
          ▼           ▼            ▼              ▼               ▼            ▼
       SCAM        BILL /       MEDICINE      PRESCRIPTION      CHAT       other
     rules +       RECEIPT      strip label   sonnet on masked  helper     "looks like…"
     Claude        amount, due  → in list?    photo → ⚠️ lines   (safe:     (fact-check:
     🟢🟡🔴          date         doctor line   → corrections     no phone   Phase 8)
          │           │                         → ✅ Save         numbers)
          │           ▼                              ▼
          │     bills + reminders            medicines + doses
          │           │  JobQueue every 30 s / 10 min │
          │           ▼                              ▼
          │   ⏰ [Paid][Later]                 💊 [✅ Taken] → no ✅ in 30 min = MISSED
          │           │                              │
          ▼           ▼                              ▼
     ┌──────────────────────── ALERT POLICY v1 (rules, per-family JSON) ─────────┐  ← NEW
     │ high risk · medium+unsure · missed dose · unpaid bill ≤2 days · fake news? │  ← NEW
     └───────────────┬──────────────────────────────────────┬──────────────────────┘
                     ▼                                      ▼
          alerts table: EVERY decision + reason      NOTIFIER → approved family only  ← NEW
          (PhD: learned deferral policy, RQ2)        "Papa received a likely KYC scam…"
                                                            ▼
                                     ┌──── FAMILY MEMBER (Telegram) ────┐  ← NEW
                                     │ /join <code> · gets short alerts  │
                                     └───────────────────────────────────┘
```

---

## ✅ Phase 8 – fact-check helper, explained simply

**What we built**
When someone forwards "news", the bot looks it up in a **database of real fact-checks** (PIB Fact Check, Alt News, BOOM, Vishvas News and others, downloaded with the free Google Fact Check Tools API):
1. **Find similar claims.** A small multilingual model (`paraphrase-multilingual-MiniLM-L12-v2`, runs on this Mac) turns the forward into numbers ("embedding") and ChromaDB finds the 3 closest fact-checked claims. Hindi and English versions of the same claim land close together.
2. **Similar enough?** If even the best one is below 0.55 similarity → *"I couldn't verify this. Please don't forward it yet."* (no Claude call, instant).
3. **Same claim?** Otherwise Claude (haiku) is asked: is the forward making *the same claim* (not just the same topic)? It must say yes with confidence ≥ 0.6.
4. **Reply** with the fact-checker's verdict (❌ false / ⚠️ misleading / ✅ true), who checked it, the date and **the link**.

**Golden rule:** the bot never makes up a verdict. No real matching fact-check → "couldn't verify". If Claude is down, only a near word-for-word match (≥ 0.92) still gets a verdict.

**Family:** a *confirmed* fake/misleading forward is logged in the alert notebook; the family is told only if they turned it on (`/alerts fake_news on`). "Couldn't verify" is never reported as fake.

**Analogy:** a librarian with a shelf of newspaper corrections. You show a rumour; the librarian finds the closest correction, a second person checks it's really about the same thing, and you get the clipping — or "I don't have anything on this".

**Files:** `scripts/fetch_factchecks_google_api.py` → `data/factchecks/factchecks.jsonl`; `scripts/build_factcheck_index.py` → `data/factchecks/chroma/`; `src/helpers/factcheck.py`; `tests/test_factcheck.py`.

**Verified:** with sample records, a reworded English forward, a Hindi translation and a "₹500 star note" forward all matched the right fact-check; "Jio raised prices" (same topic, different claim) and an unrelated true fact → "couldn't verify".

---

## 🛠️ Phase 9 (part 1) – the measuring tools, explained simply

**What we built:** an exam for the bot.
- **Question paper:** you collect ~150 real messages and photos into CSV files (templates in `data/templates/`, rules in `docs/LABELLING_GUIDE.md`).
- **Answer key:** for each one you write the right answer: what type it is, how risky, and what the bot should do (`explain` / `warn` / `involve_family`).
- **Checking the paper:** `build_golden_set.py` masks personal details, `dedupe_and_split.py` removes near-copies and keeps the 2 oldest examples per type aside for Claude's prompts (so the bot never sees test questions in advance), `validate_golden_set.py` checks everything and measures how much two labellers agree (**Cohen's kappa**: 1 = always agree, 0 = like guessing).
- **Marking:** `eval/run_eval.py` runs every item through the same code as the bot and fills a results table, with each metric explained in one line, plus 5 example mistakes.

**Analogy:** a driving test. The route (golden set) is fixed in advance and the examiner never shows it to the learner; the score sheet has separate boxes for steering (router), braking (scam warnings), false alarms, and so on.

**First finding (5-item smoke test):** a genuine bank debit SMS was routed as a "bill". Real data will show how common that is.

**Waiting for:** the real data collection (Aditi), then the full run.

---

## 🛡️ New scam tricks + a bot that keeps learning, explained simply

**1. Three tricks the bot now knows**
| Trick | What the crook says | Why it's a lie |
|---|---|---|
| **QR / ₹1 refund** (`qr_refund`) | "Scan this QR / enter your UPI PIN to receive your refund", "send ₹1 first, it comes back, then send more and get extra" | A QR code or UPI PIN **always sends** money, never receives it. The ₹1 "refund" is bait for bigger payments. |
| **Dangerous link** (`malicious_link`) | "Download this app / .apk to redeem points", "click to claim" | An app from a link can take over the phone and empty the bank account. |
| **Fake shopping** (`fake_shopping`) | "iPhone ₹999! Limited stock, pay in advance, no COD" | Real prices are 50–100× higher; the goods never come. |

- **QR codes in photos are now read on this Mac** (OpenCV). A UPI payment code becomes a line like *"UPI PAYMENT code (scanning it SENDS money) to [UPI:personal], amount ₹1, note: refund"*, and the scam helper judges it.
- **Privacy fix found while testing:** when a photo had no text, Claude's photo reader could decode the QR itself and see the payee's UPI ID. Now every QR is **blacked out** in the copy sent to Claude, and "no text" stays empty instead of chatty sentences.
- A shop's QR on its own is **not** called a scam (low risk); a QR plus a "refund / prize / receive" story is high.

**2. The learning loop (gets better over time)**
1. **👍 / 👎 buttons** under every scam and fact-check answer.
2. A **👎**, or a scam that Claude rated HIGH but the rules missed, is **saved for review** (only the masked text).
3. Once a week, **you** run `python -m scripts.review_scam_lessons`. For each case: add a **pattern** (a phrase; the running bot uses it at once, no restart), save it as a **training example**, or mark "not a scam".
4. Approved patterns live in `data/scam_patterns/learned_patterns.json`, and are also shown to Claude as "recently reported tricks".
5. Saved examples (`data/private/learned_examples.csv`) become training data for the small classifier in **Phase 10**, retrained every month.

**A human approves everything.** The bot never learns automatically from a message, because a crook could otherwise "teach" it that scams are safe.

**Analogy:** a security guard's notebook. Every time a new con slips past, the supervisor writes the trick in the notebook, and every guard reads it the next morning.

---

## 📷 Training the scanner-scam detector without a real scanner

Aditi can't photograph a real scam QR, so `scripts/make_qr_scam_fixtures.py` **generates** them: a real UPI QR (payload we control) under a caption from documented frauds ("scan to receive refund", "₹1 first", "you won a prize"), plus genuine shop QRs as negatives. `--check` runs every image through the exact photo pipeline (OCR → read QR → mask → route → scam check).

**These images are SYNTHETIC robustness fixtures, not real data, so they never enter the golden set or the headline metrics (planner rule 5.1).** They exist to harden and regression-test the scanner path.

**Result (15 images):** 10/10 scam QRs flagged 🔴 high, 5/5 genuine shop QRs left calm, 0 payee UPI-ID leaks.

**Tuning this surfaced:** routing *any* payment QR to the scam helper wrongly warned on real shop QRs (the merchant-vs-personal guess is unreliable — real shops use personal-looking handles). Fixed: a QR photo is treated as a scam only when a **scam story** is present ("receive/refund/prize", "₹1 first", an app link), not from the handle alone. The scam is the story around the QR, never the QR by itself.

---

## 📊 Phase 11 – family dashboard, explained simply

A web page a family member opens to see how their elderly relative is doing, without reading a single message.

**How they get in:** the relative sends **/family** to the bot and shares the 6-digit code; the member types that code on the dashboard and sees **only** that relative. (A "local/demo mode" checkbox skips the code when testing on this computer.)

**What it shows**
- **Cards:** scams checked this week (and how many alerted family), fake forwards checked, medicine taken-on-time %, bills unpaid.
- **Recent activity:** every alert with its **reason** and whether family was told — the same "notebook" the PhD research question needs.
- **💊 Medicines:** the list, a taken-vs-missed bar chart for 14 days, and every dose.
- **🧾 Bills:** amount, due date, and "in 3d / overdue / paid".
- **📊 Results & learning:** shows `eval/results/RESULTS.md` (once the golden set is run) and the count of saved scam lessons.

**Privacy:** the dashboard shows *what kind* of problem and when — **never** the message text, phone numbers or account numbers.

**Built as two parts:** `dashboard/data.py` (pure read-only SQLite queries, fully unit-tested — 5 tests) and `dashboard/app.py` (the Streamlit page). Verified it serves (HTTP 200) and reads the real test database.

**Run:** `streamlit run dashboard/app.py`

**Analogy:** a one-page "report card" on the fridge. It says *how the week went* (scams stopped, medicines on time, a bill due Friday) — never the private letters themselves.

---

## 📦 Phase 12 – packaging, explained simply

The last building phase: making the project easy for anyone to run, test and read.

- **`Dockerfile` + `docker-compose.yml`:** one command (`docker compose up`) starts the bot, the dashboard and a free local AI model (Ollama) together. Note: the Claude backend needs the developer's personal login, so Docker uses the local model instead.
- **`.github/workflows/tests.yml`:** every time code is pushed to GitHub, all tests run automatically (with no Claude calls). A green badge shows they pass.
- **`README.md`:** the project's front page — the problem (Ramesh's story), what it does, an architecture diagram, the real-data benchmark, where results go, the safety and privacy design, setup (local + Docker), limitations, and the **PhD research roadmap** (the four research questions).
- **`.dockerignore`:** keeps secrets and private data out of the image.

**Still your part:** record a 2-minute demo screen recording (macOS: Cmd+Shift+5) and drop it in `docs/demo.gif`, then make the repo public **only after** the privacy check prints nothing:
`git ls-files data/ | grep -E "private|audio|raw"`

All **270 tests pass**.

---

## 🗂️ Collecting data, honestly (fake-news prefill + Phase 10 training set)

Aditi asked me to collect scam messages. Important boundary: **I must never invent scam texts with fake source URLs** — that would fabricate the research benchmark. Real Indian scam SMS mostly live in copyrighted news or social-media screenshots, which can't be bulk-copied, so the 40 golden scams stay a manual (but quick) human task from official warning pages.

Two things I *could* collect cleanly, and did:

1. **`scripts/prefill_fake_news_from_db.py`** — fills `data/raw/fake_news.csv` with ~28 **matchable** fake-news items drawn from our own licensed fact-check database (real claim, verdict, publisher, URL), spread across topics and both languages. Aditi only rewords each into natural "forward" wording. (The 10–15 "unverifiable" items — claims *not* in the database — are still collected by hand.)
2. **`scripts/fetch_training_data.py`** — downloads the real, research-licensed **UCI SMS Spam Collection** (5,159 messages) plus any human-approved examples from the learning loop → `data/public_datasets/train_messages.csv`, the training set for the optional Phase 10 classifier. Noted honestly: UCI is English/older (domain gap), and the **golden TEST set is never mixed in** — the headline result is always on our real Indian golden set.

Both data files are git-ignored (regenerable); only the scripts are committed.

---

## 🤖 Phase 10 – small scam classifier on real public data, explained simply

**What we built:** a lightweight "is this a scam?" model that acts as **one extra signal** alongside the rules and Claude.
- **`scripts/train_scam_classifier.py`** — TF-IDF (word + character n-grams; char n-grams cope with Hinglish spelling) → Logistic Regression, trained on the **real UCI SMS Spam Collection** (5,159 messages) plus any human-approved examples from the learning loop. Saved to `models/scam_classifier.joblib`.
- **`ml/scam_classifier.py`** — loads the model and returns a scam probability; if the file is missing, the bot behaves exactly as before.
- Wired into `src/helpers/scam.py` as an opt-in signal (`SCAM_CLASSIFIER=on`): only when it's quite sure (≥ 0.75) does it add one "ml_scam" signal — it nudges, never overrides.
- **`scripts/compare_scam_configs.py`** — the planner's 3-way comparison on OUR golden set.

**Held-out metric on the public data:** scam F1 ≈ 0.96 (English SMS).

**Honest result on our real golden set (19 items: 1 scam, 18 normal — small, indicative):**

| Config | Precision | Recall | F1 | False-alarm (normal) |
|---|---|---|---|---|
| rules only | 0% | 0% | 0% | 16.7% |
| rules + Claude | 14% | 100% | 25% | 33.3% |
| rules + Claude + ML | 14% | 100% | 25% | 33.3% |

**What this tells us (the honest story the planner wanted):**
1. **The classifier added nothing on Indian/Hinglish messages** — exactly the predicted *domain gap*: a model trained on old English SMS doesn't fire on Indian scam styles. Useful as a documented negative result, not a win.
2. **Claude catches the scam the rules miss** (recall 0% → 100%) but **over-flags promotional messages** (false alarms up to 33%). That points to the real next need: **more real normal + scam data** to tune the false-alarm rate — not a bigger English model.
3. The headline number is always computed on our **real golden set**, never the classifier's own English split.

**Analogy:** we hired a spam-sniffing dog trained in another country. It's excellent at home (English SMS) but doesn't recognise local scams — so it rides along as a quiet extra opinion, off by default, until we train it on local data.

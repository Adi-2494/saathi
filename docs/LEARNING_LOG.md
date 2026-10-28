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


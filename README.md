# 🛡️ Saathi-Rakshak — a safety companion for elderly users

> *Saathi* = companion, *Rakshak* = protector. A Telegram bot that helps elderly Indian users deal with **scams, fake forwards, bills, and medicines** — in simple Hindi, English or Hinglish — and quietly tells a family member when something is really wrong.

[![tests](https://github.com/Adi-2494/saathi/actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)

---

## 1. The problem

Ramesh, 72, gets a WhatsApp message: *"Your SBI account will be blocked today — update KYC: sbi-kyc-verify[.]xyz"*. His daughter Aditi is at work. He forwards "news" that turns out to be false, forgets his BP medicine, and misses an electricity bill. He doesn't want to bother his children for every little thing, and they can't watch over him all day.

Elderly users are the most targeted by UPI/KYC scams, fake "government scheme" forwards, and fraud QR codes — and the least comfortable judging them. **Saathi-Rakshak sits in the one app they already use (Telegram)**, reads what they forward, explains it kindly, and alerts family only when it matters.

## 2. What it does

Forward a message, photo, or voice note. The bot figures out what it is and helps:

| You send… | The bot… |
|---|---|
| A suspicious SMS/WhatsApp message | Rates the **scam risk** (🟢/🟡/🔴) with simple reasons and what to do |
| A **QR code** "scan to get your refund" | Warns: a QR/UPI-PIN only **sends** money — a common fraud |
| A "news" forward | Checks it against **real fact-checks** and replies with the verdict + link, or honestly "couldn't verify" |
| A **bill photo** | Reads the amount and due date, and reminds you before it's due |
| A **medicine strip** or prescription | Reads the name/strength; sets dose reminders with a ✅ Taken button |
| A voice note (Hindi/Hinglish) | Transcribes it and does all of the above |

If something is dangerous (a high-risk scam, a missed dose, a bill about to be overdue), it **alerts a linked family member** — with the *kind* of problem, never the private text.

> 📹 **Demo:** _(add `docs/demo.gif` — a 2-minute screen recording: scam → family alert; bill photo → reminder; missed dose → alert; fake forward → fact-check link.)_

## 3. Architecture

```mermaid
flowchart TD
    U[Elderly user on Telegram] -->|text / photo / voice| H[Bot handlers]
    H --> UND[Understand: OCR · speech · QR · language · redaction]
    UND --> R{Router}
    R -->|scam| S[Scam helper: rules + Claude + learned patterns]
    R -->|fake_news| F[Fact-check: vector search + Claude confirm]
    R -->|bill| B[Bill reader + reminders]
    R -->|medicine| M[Medicine reader + dose reminders]
    R -->|chat| C[Friendly reply]
    S & F & B & M --> AP[Alert policy v1]
    AP -->|only if it matters| FAM[Family member on Telegram]
    AP --> LOG[(Decision log — research data)]
    S & F & B & M --> DB[(SQLite)]
    DB --> DASH[Streamlit family dashboard]
    F -.reads.-> FC[(Fact-check index — real fact-checks)]
```

- **AI backend is switchable.** Default: **Claude Code headless** (`claude -p`) on the developer's machine. Fallback/alternative: a **free local model via Ollama** (`LLM_BACKEND=ollama`) so the bot keeps working if Claude is unavailable.
- **Rules first, AI second.** Fast keyword rules catch the obvious cases offline; Claude is asked only when needed, and its answers are cached.

## 4. Real-data golden set

Quality is measured on a **real-data** benchmark (~150 items: scams, fake forwards, normal messages, bill and medicine photos, voice notes) — **no AI-generated or invented examples**. Each item is anonymised, labelled (type, risk, correct action) by two independent labellers, and split so test items never appear in prompts.

See **[docs/DATASHEET.md](docs/DATASHEET.md)** (sources, counts, anonymisation, inter-rater agreement) and **[docs/LABELLING_GUIDE.md](docs/LABELLING_GUIDE.md)**.

> The synthetic QR-scam images in `data/fixtures/` are **only** for hardening the scanner code path; they are kept **out** of the golden set and the results below.

## 5. Results

Run `python eval/run_eval.py` to score the full pipeline and write `eval/results/RESULTS.md`.

| Component | Metrics |
|---|---|
| Router | accuracy, per-type precision/recall, confusion matrix |
| Scam helper | precision/recall/F1 on risky messages; **false-alarm rate on normal messages** |
| Fact-check | verdict accuracy; "couldn't verify" accuracy; **wrong-verdict count (must be ≈0)** |
| Bills / Medicine | amount & due-date exact-match; name & strength match |
| Voice | word error rate; routing accuracy |
| Alert policy | agreement with the labelled action; family alerts per 100 messages |
| Cost & speed | seconds per message; Claude calls per message |

> _Results are produced once the golden set is collected (Phase 9). The table and 5 honest example errors are written to `eval/results/RESULTS.md` and shown on the dashboard's "Results" tab._

## 6. Safety & privacy by design

- **Redaction before anything leaves the device.** Phone numbers, account/card numbers, Aadhaar/PAN, OTPs and links are masked (`src/core/redact.py`); UPI IDs keep only their *pattern*, links keep only a **defanged** domain (`site[.]xyz`). QR codes are blacked out in any image sent to the vision model.
- **Never acts for the user.** It never clicks links, never shares OTPs, never gives phone numbers or websites from memory (only 1930 and cybercrime.gov.in).
- **Never invents a fact-check verdict** — every verdict comes from a real published article, with its link.
- **Family consent & minimal sharing.** A family link needs the elder's explicit ✅; alerts carry the *kind* of problem, never the message text or any number.
- **No medical advice** — medicine help is reading labels and reminders only; it always defers to a doctor.
- **Every alert decision is logged with its reason** (alert *or* no-alert) — the dataset for the deferral research.
- **Human-approved learning.** New scam tricks are only learned after a person approves them (`scripts/review_scam_lessons.py`); the bot never auto-learns from an untrusted message.

## 7. Setup

### Local (full features, Claude backend)
Needs macOS/Linux, Python 3.11, and the Claude Code CLI logged in.
```bash
brew install python@3.11 tesseract tesseract-lang ffmpeg git   # macOS
git clone https://github.com/Adi-2494/saathi.git && cd saathi
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then paste your Telegram token (from @BotFather)
python -m src.bot.main          # start the bot
streamlit run dashboard/app.py  # (optional) family dashboard
```
Optional: a free **Google Fact Check Tools API key** in `.env` enables the fact-checker — `python -m scripts.fetch_factchecks_google_api && python -m scripts.build_factcheck_index`.

### Docker (local AI model, no Claude login)
```bash
cp .env.example .env            # paste your Telegram token
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:3b   # first run only
# dashboard → http://localhost:8501
```

### Tests
```bash
pytest -q     # no Claude calls; CI runs this on every push
```

## 8. Limitations

- **Golden set is small (~150) and skewed** toward public warning sources; results are indicative, not population estimates.
- **OCR and speech** struggle with very blurry photos and heavy background noise.
- **Fact-check coverage** is only as current as the last database build; genuinely new rumours return "couldn't verify" (by design, never a guess).
- The **local Ollama model is weaker** than Claude; the Docker build trades some accuracy for independence from a personal login.
- English public spam datasets (UCI) have a **domain gap** with current Indian scams.

## 9. Research roadmap (PhD)

This prototype is the testbed for four questions:

1. **RQ1 — A real-data benchmark** for elderly-facing scam/fake-news/bill/medicine understanding in Hindi/Hinglish, with an honest baseline (rules vs rules+LLM vs rules+LLM+classifier).
2. **RQ2 — A learned family-deferral policy.** Today's alert rules are hand-written and *log every decision with its reason*; that log trains a model for **when to involve family** — frequent enough to be safe, rare enough not to annoy.
3. **RQ3 — Explanations that help.** A user study on whether the bot's simple, bilingual "why" actually improves elderly users' scam judgement.
4. **RQ4 — Privacy-preserving community intelligence.** Learning new scam patterns across users without sharing anyone's messages (the human-approved, redacted learning loop is step one).

---

*Built as a 2-day prototype with a learning log in [docs/LEARNING_LOG.md](docs/LEARNING_LOG.md). Not affiliated with any bank or government body. Report fraud in India at **1930** or **cybercrime.gov.in**.*

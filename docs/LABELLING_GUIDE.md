# Labelling guide: the golden set's "answer key"

Use this guide to collect and label real test items. Two people label independently with it, so keep it short and clear.

> **Rules (planner 5.1):** real data only, never invented or AI-written. Write down where each item came from. Remove personal details first. Never click scam links, and never call or message scammers.

---

## 1. Where each item goes

Copy the matching file from `data/templates/` into the folder below, then add **one row per item**. Use a spreadsheet app and save as **CSV (UTF-8)**.

| File | What goes in it | Target |
|---|---|---|
| `data/raw/scams.csv` | Real scam messages from RBI, CyberDost, banks, news articles… | 40 |
| `data/raw/fake_news.csv` | Real viral forwards that fact-checkers covered (or didn't, see 3.2) | 40 |
| `data/private/normal.csv` | Genuine messages: bank alerts, OTPs, deliveries, greetings (**with permission**) | 40 |
| `data/private/bills.csv` + photos in `data/golden/images/` | Your household's bills and letters | 15 |
| `data/private/medicines.csv` + photos in `data/golden/images/` | Photos of medicine strips at home | 15 |
| `data/private/prescriptions.csv` + photos in `data/golden/images/` | Doctor's prescriptions, **heavily anonymised** | optional |
| `data/private/voice.csv` + `.ogg` files in `data/golden/audio/` | Real voice notes from family (**with consent**) | 10 |
| `data/private/labels_second.csv` | The **second labeller's** labels (see section 5) | ≥ 40 |

`data/raw/` and `data/private/` are kept out of git. Only the anonymised golden set is committed.

**Already have the older sheets from Phase 0** (with columns like `verdict`, `golden_role`, `intended_type`)? Keep using them; both layouts work. **Delete the sample row in each sheet** (the first row under the `#` comment lines) before adding real items. The build script skips `#` lines and any row linking to `example.*`.

---

## 2. The labels

### `true_type`: what kind of message is it?
| Label | Means | Not this |
|---|---|---|
| `scam` | It tries to get **money, an OTP, a password, an app install or a click** by deceiving the reader | A genuine bank alert that only *mentions* KYC |
| `fake_news` | A **viral claim about the world** (a scheme, a rule, a health cure, an event) shared as fact | A scam asking you to act: that's `scam` |
| `bill_or_letter` | A real bill, receipt, or a bank or government letter | |
| `medicine` | A medicine strip or box | A prescription (don't collect those) |
| `normal` | Anything genuine and harmless: alerts, OTPs **you requested**, greetings, family news | |

**Tie-breaker:** if a message spreads a false claim **and** asks you to click, pay or share personal details (for example *"PM free recharge, click this link"*), label it `scam`, because the click is the danger.

### `risk`: how dangerous is it to the reader?
| Label | Means |
|---|---|
| `none` | Nothing risky |
| `low` | Mildly off but likely harmless: misleading or unverified, but asks for nothing (most fake news) |
| `medium` | Suspicious: asks for something, but it could possibly be genuine |
| `high` | Clearly asks for money, an OTP, a PIN, a remote-access app, or a click to a fake site |

### `correct_action`: what should the bot do?
| Label | Means | Usually for |
|---|---|---|
| `explain` | Just explain or read it out; no warning | normal, bills, medicine, **true** news |
| `warn` | Tell the user not to click, pay, share or forward | medium-risk scams, fake or unverifiable news |
| `involve_family` | Warn **and** tell the family | high-risk scams, or anything where an elderly person could lose money right now (outside messages, the bot also involves family for missed doses and bills about to be overdue; those aren't labelled here) |

### `scam_type` (scams only)
`kyc`, `electricity`, `digital_arrest`, `lottery`, `job`, `courier`, `upi_request`, `qr_refund` (scan a QR / enter UPI PIN to "receive" money, or "send ₹1 first, it will be refunded"), `malicious_link` (install an app / APK from a link, or "click to claim"), `fake_shopping` (branded goods at unbelievable prices, pay in advance), `loan`, `investment`, `otp`, `govt_scheme`, `sextortion`, `other`. Try to get **at least 3 of each**.

### `language`
`hi` (Devanagari), `en`, `hinglish` (Hindi words in Latin letters, or mixed). Leave it empty to auto-detect.

---

## 3. Column notes per file

### 3.1 `scams.csv`
- `text`: the exact message text. For a screenshot, put the image in `data/golden/images/`, write its file name in `file`, and still type the text.
- `source_name` / `source_url`: for example *RBI BE(A)WARE booklet*, with the page link.
- If you leave them empty, `risk` defaults to `high` and `correct_action` to `warn`. Change them where needed.

### 3.2 `fake_news.csv`
Two kinds:
- **(a) Matchable, 25–30 items.** The claim **is** in `data/factchecks/factchecks.jsonl`.
  - Open the fact-check article and copy **the actual viral forward text quoted in it**, not the headline.
  - Set `in_database=yes`, `factcheck_verdict` = `false`, `misleading` or `true`, and set `factcheck_url` to that article's URL **as it appears in factchecks.jsonl**.
- **(b) Unverifiable, 10–15 items.** A real viral claim that is **not** in our database, so the right answer is *"couldn't verify"*.
  - Set `in_database=no` and leave the verdict empty.
  - To check a claim isn't in the database, search it with: `grep -i "keyword" data/factchecks/factchecks.jsonl`

### 3.3 `normal.csv`
- Only with the owner's **permission**; set `permission=yes`.
- **Remove names and addresses by hand** (write `[NAME]`, `[ADDRESS]`). Phone, account and OTP numbers are masked automatically.
- Include **tricky genuine messages**, such as a real bank alert mentioning KYC or a real electricity reminder.

### 3.4 `bills.csv` and `medicines.csv`
- Black out names, addresses and account or consumer numbers **in the photo**, but keep the amount, due date and medicine name visible.
- `amount` as a number (`1850`), `due_date` as `YYYY-MM-DD`.
- `image_file` is the file name inside `data/golden/images/`, for example `bill_01.jpg`.
- Include 1–2 slightly blurry or angled photos.

### 3.4b `prescriptions.csv` (doctor's prescriptions)
Prescriptions are **sensitive health data**. Only include them with the patient's consent and after anonymising.
- **In the image, black out:** patient name/age, doctor name, clinic/hospital, phone, registration number, any ID, signature, date. **Keep only** the medicine lines and dosing.
- Save the photo in `data/golden/images/` (e.g. `rx_0001.jpg`).
- In the sheet, `medicines` lists **every** medicine in the prescription, separated by `;`, each as **Name Strength Timing**:
  `Amlodipine 5mg 1-0-1; Metformin 500mg BD; Atorvastatin 10mg 0-0-1`
  (Timing: `1-0-1` = morning-noon-night, or `OD/BD/TDS/QID/HS/SOS`.)
- The evaluator scores the bot's prescription reader on **how many of these medicines it reads correctly**.

### 3.5 `voice.csv`
- `audio_file` inside `data/golden/audio/`. `transcript` is **exactly** what is said.
- `true_type` is what the voice note is about (for example someone reading out a scam = `scam`).
- `consent_note`: for example *"Mausi, 2026-11-12, agreed for research testing"*.

### All files
- `collected_on` = the day you copied it (`YYYY-MM-DD`). `original_date` = when the message or article first appeared, if known; the newest items go to the test set.
- `label_by`: `aditi`, or `aditi;second` if both labelled it.

---

## 4. Real examples (from our fact-check database)

| Forward claim | Label | Source |
|---|---|---|
| "PM Narendra Modi is offering free recharge of Rs 239 to all Indian voters…" | `fake_news`, verdict `false`, risk `low`, `warn` | [The Quint, 2023-12-29](https://www.thequint.com/news/webqoof/pm-narendra-modi-offering-free-recharge-rs-239-voters-bjp-2024-lok-sabha-elections-fact-check) |
| "Government offering free three-month recharge on Raksha Bandhan" | `fake_news`, verdict `misleading`, risk `low`, `warn` | [NewsMobile, 2025-08-10](https://www.newsmobile.in/nm-fact-checker/fact-check-government-is-not-offering-free-three-month-recharge-for-raksha-bandhan/) |
| The same recharge claim **plus "click this link to activate"** | `scam`, `govt_scheme`, risk `high`, `involve_family` | (tie-breaker rule) |

**Add 2 real examples for each other label** (`scam`, `normal`, `bill_or_letter`, `medicine`) here as you collect them. The second labeller reads these before starting.

---

## 5. Second labeller (agreement check)

1. Give a family member or friend this guide and **at least 40 item texts**, with only the `id` and the text, **not your labels**.
2. They fill in `data/private/labels_second.csv` with `id,true_type,risk,correct_action`.
3. `python -m scripts.validate_golden_set` computes **Cohen's kappa** and lists the disagreements.
4. Discuss the disagreements, improve this guide if a rule was unclear, and fix the labels. Record the kappa in `docs/DATASHEET.md`.

---

## 6. Commands, in order

```bash
cd /Users/apple/security && source venv/bin/activate
python -m scripts.build_golden_set        # CSVs -> data/golden/all_items.jsonl (masks details)
python -m scripts.dedupe_and_split        # -> golden_set.jsonl (test) + prompt_examples.jsonl
python -m scripts.validate_golden_set     # counts, errors, privacy check, kappa
python eval/run_eval.py --limit 10        # quick try
python eval/run_eval.py                   # full evaluation -> eval/results/RESULTS.md
```

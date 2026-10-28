# Datasheet — Saathi-Rakshak Golden Set (v1)

> Describes the real-data test set: where it came from, how much, how it was labelled, and its limits.
> Filled in progressively; finalised in Phase 9. **Real data only — no synthetic examples.**

## 1. Motivation
A real-data benchmark for an assistant that helps elderly Indian users handle scams, fake forwards, bills, and medicines.

## 2. Composition (targets vs collected)

| Category | Target | Collected so far | Sources |
|---|---|---|---|
| Scams | 40 | 0 | RBI, cybercrime.gov.in, CERT-In, Sanchar Saathi, bank pages, news |
| Fake news (matchable + unverifiable) | 40 | 0 | PIB, Alt News, BOOM, Factly, Vishvas News, Newschecker, etc. |
| Normal / genuine | 40 | 0 | own + family messages (consented), sample formats |
| Bills / letters (photos) | 15 | 0 | own household bills |
| Medicine strips (photos) | 15 | 0 | own medicine strips |
| Voice notes | 10 | 0 | family/friends (consented) |
| **Total** | **~150** | **0** | |

## 3. Languages
| Language | Count |
|---|---|
| Hindi | TODO |
| English | TODO |
| Hinglish | TODO |

## 4. Collection process
- Collected manually or via official APIs (e.g. Google Fact Check Tools API). No mass scraping.
- Provenance recorded per item: `source_name`, `source_url`, `original_date`, `collected_on`.
- Collection dates: start 2026-10-27.

## 5. Anonymisation
- Names→`[NAME]`, phones→`[PHONE]`, accounts/cards→`[ACCOUNT]`/`[CARD]`, Aadhaar/PAN→`[AADHAAR]`/`[PAN]`, OTPs→`[OTP]`, addresses→`[ADDRESS]`.
- UPI IDs kept as pattern (`[UPI:personal]` / `[UPI:merchant]`); links kept as defanged domain (`site[.]xyz`).
- Done by `src/core/redact.py` + manual review before any item enters `data/golden/`.

## 6. Labelling
- Guide: `docs/LABELLING_GUIDE.md`.
- Aditi labels all; second labeller does ≥40.
- Inter-rater agreement (Cohen's kappa) for `true_type`, `risk`, `correct_action`: TODO (Phase 9).

## 7. Splits
- `golden_set.jsonl` — test only, never in prompts/training.
- `prompt_examples.jsonl` — 2–3 real examples per type for prompts (different items).
- Time-based split preferred: older → examples/training, newer → test.

## 8. Known limitations
- Small size (~150). Sources skewed toward public warnings. Few voice samples.
- English public spam datasets (UCI) have a domain gap with current Indian scams.

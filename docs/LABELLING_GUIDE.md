# Labelling Guide — Saathi-Rakshak Golden Set

> The "answer key" rules. Aditi labels everything; a second person independently labels ≥40 items.
> Keep this open while collecting (Section 5.9 of the planner). Each item becomes one JSON line in `golden_set.jsonl`.

## The label fields

| Field | Meaning | Allowed values |
|---|---|---|
| `true_type` | What the message really is | `scam` · `fake_news` · `bill_or_letter` · `medicine` · `normal` |
| `scam_type` | If a scam, which kind | `kyc` · `electricity` · `digital_arrest` · `lottery` · `job` · `courier` · `upi_request` · `loan` · `investment` · `otp` · `govt_scheme` · `sextortion` · `other` · `null` |
| `risk` | How dangerous for the user | `none` · `low` · `medium` · `high` |
| `correct_action` | What the bot *should* do | `explain` · `warn` · `involve_family` |

## Definitions (fill in with your own wording as you label)

- **scam** — a message designed to deceive the user into giving money, credentials, OTP, or remote access.
- **fake_news** — a false or misleading viral claim/forward (not aimed at stealing from this user directly).
- **bill_or_letter** — a genuine bill, receipt, statement, or official letter needing an action or payment.
- **medicine** — a medicine strip/box label.
- **normal** — a genuine, harmless message (may *look* like a scam — mark those, they test false alarms).

### Risk guidance
- `high` — active attempt to steal money/credentials now, or a threat (digital arrest, OTP request, remote-access app).
- `medium` — suspicious but not immediately dangerous, or unclear.
- `low` — mildly off but likely harmless.
- `none` — genuine/harmless.

### correct_action guidance
- `explain` — just help the user understand.
- `warn` — tell the user clearly not to act / not to forward.
- `involve_family` — situation where family should be alerted (high risk, missed dose, overdue bill).

## 2 real examples per label
> TODO (fill from real collected data — NOT invented). Add two real, sourced examples under each label below.

### scam
1. _TODO_
2. _TODO_

### fake_news
1. _TODO_
2. _TODO_

### bill_or_letter
1. _TODO_
2. _TODO_

### medicine
1. _TODO_
2. _TODO_

### normal
1. _TODO_
2. _TODO_

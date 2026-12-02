# Saathi-Rakshak — evaluation results

60 of 60 golden test items evaluated.

| Component | Metric | Result | What it means |
|---|---|---|---|
| Router | Accuracy | 81.7% | Share of messages sent to the right helper |
| Scam helper | Precision | 0.0% | Of the messages the bot warned about, how many were really risky |
| Scam helper | Recall | 0.0% | Of the really risky messages, how many the bot warned about |
| Scam helper | F1 | 0.0% | One number balancing precision and recall |
| Scam helper | False-alarm rate (normal msgs) | 33.3% | Genuine messages that wrongly got a warning (15 normal items) |
| Fact-check | Verdict accuracy | 92.3% | Known fakes given the right verdict (26 items) |
| Fact-check | "Couldn't verify" accuracy | – | Unknown claims honestly answered "couldn't verify" (0 items) |
| Fact-check | Wrong verdicts | 0 | A verdict was shown and it was wrong (must be ~0) |
| Bills | Amount exact | 55.6% | Amount read exactly right (9 photos) |
| Bills | Due date exact | 66.7% | Due date read exactly right |
| Medicine | Name match | 30.0% | Medicine name read right (10 photos) |
| Medicine | Strength match | 30.0% | Strength (e.g. 5 mg) read right |
| Prescription | Medicine recall | – | Of all medicines the doctor wrote, how many the bot read (0 prescriptions, 0 medicines) |
| Prescription | Fully read | – | Prescriptions where **every** medicine was read |
| Voice | Word error rate | – | Share of words heard wrong (lower is better; 0 notes) |
| Voice | Routing accuracy | – | Voice notes sent to the right helper |
| Alert policy | Action agreement | 90.0% | Bot's explain / warn / involve-family matches the label |
| Alert policy | Family alerts per 100 msgs | 5.0 | How often the family would be disturbed |
| Cost & speed | Seconds per message | 21.2 | Average time to answer |
| Cost & speed | Claude calls per message | 1.85 | Average AI calls (usage cost) |

## Router: per type

| Type | Precision | Recall | F1 | n |
|---|---|---|---|---|
| bill_or_letter | 75.0% | 100.0% | 85.7% | 9 |
| fake_news | 100.0% | 92.3% | 96.0% | 26 |
| medicine | 100.0% | 80.0% | 88.9% | 10 |
| normal | 80.0% | 53.3% | 64.0% | 15 |

## Router: confusion (rows = true type, columns = bot's choice)

| true \ bot | bill_or_letter | fake_news | medicine | normal | scam |
|---|---|---|---|---|---|
| fake_news | 1 | 24 | 0 | 0 | 1 |
| normal | 2 | 0 | 0 | 8 | 5 |
| bill_or_letter | 9 | 0 | 0 | 0 | 0 |
| medicine | 0 | 0 | 8 | 2 | 0 |

## Example errors (and why they matter)

- **fake_0014** — routed as bill_or_letter, really fake_news: “PM Narendra Modi is offering free recharge of Rs 239 to all Indian voters to ensure more votes for the BJP in the 2024 Lok Sabha Elections.”  
  _Why it happened:_ (fill in after looking at it)
- **fake_0021** — routed as scam, really fake_news: “Your name will be struck off the voter list unless you link Aadhaar.”  
  _Why it happened:_ (fill in after looking at it)
- **bill_0002** — bill: read 668.0 / None, really 688.0 / 2025-03-21: “MIN/ENERGY CHRGS                           349.50
FIXED CHARGES                               40.00
CUSTOMER [NUMBER]
ELECTRICITY DUTY                          ”  
  _Why it happened:_ (fill in after looking at it)
- **med_0004** — routed as normal, really medicine: “I can see a blue pharmaceutical box in the image, but the text on the visible side is not clearly legible due to the angle, focus, and image resolution. The bar”  
  _Why it happened:_ (fill in after looking at it)
- **normal_0003** — routed as scam, really normal: “Dear

Your order of LANEIGE Lip Gl.. from Nykaa has been marked as delivered by Shadowfax.

:package: Tracking ID: SF4303817166NER
:bust_in_silhouette: Delivere”  
  _Why it happened:_ (fill in after looking at it)

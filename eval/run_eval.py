"""Run the golden set through the full pipeline and compute every metric (planner Phase 9).

Same code as the bot (understand -> router -> helper -> alert policy), no Telegram.
Nothing is sent to anyone; no family alerts are logged (only the policy is asked).

Run:
    python eval/run_eval.py                 # whole test set, fresh Claude calls
    python eval/run_eval.py --limit 10      # quick try on 10 items
    python eval/run_eval.py --use-cache     # reuse cached Claude answers (saves usage;
                                            #   then speed / call counts aren't realistic)
Writes eval/results/results.json, eval/results/RESULTS.md, eval/results/predictions.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:                      # so `python eval/run_eval.py` works
    sys.path.insert(0, str(ROOT))

from eval import metrics as m  # noqa: E402
from src.core import llm, redact  # noqa: E402
from src.family import alert_policy  # noqa: E402
from src.understand import language  # noqa: E402
from src.understand.message import Message  # noqa: E402

GOLDEN = ROOT / "data" / "golden"
RESULTS = ROOT / "eval" / "results"
WARN_RISKS = ("medium", "high")


# --------------------------------------------------------------------------- #
# One item through the pipeline
# --------------------------------------------------------------------------- #
def to_message(it: dict) -> Message:
    """Golden item -> the same Message the Telegram handlers would build."""
    if it["input_type"] == "text":
        text = it["text"]                              # stored already redacted
        return Message(text=text, input_type="text", language=language.detect(text),
                       redaction_flags=redact.flags_from_redacted(text),
                       # texts in the set are messages RECEIVED from others
                       is_forwarded=True)
    path = str(GOLDEN / it["file"])
    qr_flags = {}
    if it["input_type"] == "image":
        from src.understand import ocr, qr
        raw, lang = ocr.image_to_text(path), None
        qr_text, qr_flags = qr.describe(path)          # same as the bot's photo handler
        if qr_text:
            raw = f"{raw}\n{qr_text}".strip()
    else:
        from src.understand import speech
        raw, lang = speech.transcribe(path)
    clean, flags = redact.redact(raw)
    flags.update(qr_flags)
    return Message(text=clean, input_type=it["input_type"],
                   language=language.detect(raw) if raw else (lang or "en"),
                   file_path=path, raw_text=raw, redaction_flags=flags)


def bot_type(route_type: str) -> str:
    """The router has two extra types the golden set folds in."""
    return {"chat": "normal", "prescription": "medicine"}.get(route_type, route_type)


def run_item(it: dict) -> dict:
    from src.helpers import bill, factcheck, medicine, scam
    from src.router import router

    t0, calls0 = time.time(), llm.usage_count()
    is_rx = bool((it.get("expected_facts") or {}).get("is_prescription"))
    msg = to_message(it)
    r = router.route(msg)
    rtype = r.type
    if rtype == "medicine" and router.looks_like_prescription(msg.text):
        rtype = "prescription"                       # same rule as the bot
    pred = {"id": it["id"], "true_type": it["true_type"], "input_type": it["input_type"],
            "routed": bot_type(rtype), "route_source": r.source, "transcript": msg.text,
            "risk": "none", "action": "explain", "family_alert": False}

    if rtype == "scam":
        v = scam.analyze(msg.text, msg.redaction_flags, msg.language)
        d = alert_policy.decide_scam(v.risk, v.confidence, alert_policy.DEFAULT_SETTINGS)
        pred.update(risk=v.risk, confidence=v.confidence, scam_type=v.scam_type,
                    family_alert=d.alert,
                    action="involve_family" if d.alert else ("warn" if v.risk in WARN_RISKS else "explain"))
    elif rtype == "fake_news":
        fc = factcheck.check(msg.text, msg.redaction_flags, msg.language)
        verdict = fc.match.verdict if fc.status == "match" else "unverifiable"
        pred.update(fc_status=fc.status, fc_verdict=verdict,
                    fc_url=fc.match.url if fc.match else None,
                    action="explain" if verdict == "true" else "warn",
                    family_alert=(verdict in ("false", "misleading")
                                  and alert_policy.decide_fake_news(alert_policy.DEFAULT_SETTINGS).alert))
    elif rtype == "bill_or_letter":
        b = bill.analyze(msg.text, msg.language)
        pred.update(amount=b.amount, due_date=b.due_date.isoformat() if b.due_date else None,
                    doc_type=b.doc_type)
    elif rtype in ("medicine", "prescription") and not is_rx:
        lab = medicine.read_label(msg.text)
        pred.update(med_brand=lab.brand_name, med_generic=lab.generic_name,
                    med_strength=lab.strength)
    if is_rx:
        # A prescription is always scored by the multi-medicine reader on the
        # masked photo (mirrors the bot), whatever the router chose.
        from src.helpers import prescription
        from src.understand import ocr
        rx = prescription.read_image(ocr.masked_copy(str(GOLDEN / it["file"])))
        pred["rx_medicines"] = [rm.name for rm in rx.medicines]
    pred["seconds"] = round(time.time() - t0, 2)
    pred["claude_calls"] = llm.usage_count() - calls0
    return pred


# --------------------------------------------------------------------------- #
# Metrics over all predictions
# --------------------------------------------------------------------------- #
def compute(items: list, preds: list) -> dict:
    by_id = {p["id"]: p for p in preds}
    pairs = [(it, by_id[it["id"]]) for it in items if it["id"] in by_id and "error" not in by_id[it["id"]]]
    res: dict = {"n_items": len(items), "n_evaluated": len(pairs),
                 "n_failed": len(items) - len(pairs)}

    gold_t = [it["true_type"] for it, _ in pairs]
    pred_t = [p["routed"] for _, p in pairs]
    res["router"] = {"accuracy": m.accuracy(gold_t, pred_t),
                     "per_type": m.per_class_prf(gold_t, pred_t),
                     "confusion": m.confusion(gold_t, pred_t)}

    warned = lambda p: p["risk"] in WARN_RISKS
    res["scam"] = m.prf([it["risk"] in WARN_RISKS for it, _ in pairs], [warned(p) for _, p in pairs])
    normal = [(it, p) for it, p in pairs if it["true_type"] == "normal"]
    res["scam"]["false_alarm_rate"] = (
        m.mean([p["action"] != "explain" for _, p in normal]) if normal else None)
    res["scam"]["n_normal"] = len(normal)

    fn = [(it, p) for it, p in pairs if it["true_type"] == "fake_news"]
    exp = lambda it: (it.get("expected_facts") or {}).get("factcheck_verdict")
    got = lambda p: p.get("fc_verdict", "unverifiable")
    matchable = [(it, p) for it, p in fn if exp(it) != "unverifiable"]
    unmatchable = [(it, p) for it, p in fn if exp(it) == "unverifiable"]
    res["factcheck"] = {
        "n_matchable": len(matchable), "n_unverifiable": len(unmatchable),
        "verdict_accuracy": m.mean([got(p) == exp(it) for it, p in matchable]) if matchable else None,
        "couldnt_verify_accuracy": m.mean([got(p) == "unverifiable" for _, p in unmatchable]) if unmatchable else None,
        # a verdict was SHOWN and it was not the right one: the dangerous error
        "wrong_verdicts": sum(got(p) != "unverifiable" and got(p) != exp(it) for it, p in fn),
    }

    bills = [(it, p) for it, p in pairs if it["true_type"] == "bill_or_letter"]
    def amount_ok(it, p):
        e, g = (it.get("expected_facts") or {}).get("amount"), p.get("amount")
        return e is not None and g is not None and abs(float(e) - float(g)) < 0.5
    res["bill"] = {"n": len(bills),
                   "amount_exact": m.mean([amount_ok(it, p) for it, p in bills]) if bills else None,
                   "due_date_exact": m.mean([(it.get("expected_facts") or {}).get("due_date") == p.get("due_date")
                                             for it, p in bills]) if bills else None}

    is_rx = lambda it: (it.get("expected_facts") or {}).get("is_prescription")
    meds = [(it, p) for it, p in pairs if it["true_type"] == "medicine" and not is_rx(it)]
    def name_ok(it, p):
        f = it.get("expected_facts") or {}
        names = [p.get("med_brand"), p.get("med_generic")]
        return m.name_matches(f.get("medicine") or "", names) or m.name_matches(f.get("generic_name") or "", names)
    res["medicine"] = {"n": len(meds),
                       "name_match": m.mean([name_ok(it, p) for it, p in meds]) if meds else None,
                       "strength_match": m.mean([bool((it.get("expected_facts") or {}).get("strength"))
                                                 and m.norm_strength(it["expected_facts"]["strength"])
                                                 == m.norm_strength(p.get("med_strength", ""))
                                                 for it, p in meds]) if meds else None}

    # Prescriptions: of all medicines the doctor wrote, how many the bot read (recall),
    # and how many prescriptions were read completely (every medicine found).
    rx = [(it, p) for it, p in pairs if is_rx(it)]
    def rx_recall(it, p):
        expected = [md["name"] for md in (it["expected_facts"].get("medicines") or []) if md.get("name")]
        got = p.get("rx_medicines") or []
        if not expected:
            return None
        return sum(m.name_matches(name, got) for name in expected) / len(expected)
    recalls = [rx_recall(it, p) for it, p in rx]
    recalls = [x for x in recalls if x is not None]
    res["prescription"] = {
        "n": len(rx),
        "total_medicines": sum(len(it["expected_facts"].get("medicines") or []) for it, _ in rx),
        "medicine_recall": m.mean(recalls) if recalls else None,
        "fully_read": m.mean([x == 1.0 for x in recalls]) if recalls else None,
    }

    voice = [(it, p) for it, p in pairs if it["input_type"] == "voice"]
    res["voice"] = {"n": len(voice),
                    "wer": m.mean([m.wer(it.get("text", ""), p["transcript"]) for it, p in voice]) if voice else None,
                    "routing_accuracy": m.mean([it["true_type"] == p["routed"] for it, p in voice]) if voice else None}

    res["alert_policy"] = {
        "action_agreement": m.accuracy([it["correct_action"] for it, _ in pairs], [p["action"] for _, p in pairs]),
        "action_confusion": m.confusion([it["correct_action"] for it, _ in pairs], [p["action"] for _, p in pairs]),
        "family_alerts_per_100": 100 * m.mean([p["family_alert"] for _, p in pairs]) if pairs else 0.0,
    }
    res["cost_speed"] = {"avg_seconds": m.mean([p["seconds"] for _, p in pairs]),
                         "avg_claude_calls": m.mean([p["claude_calls"] for _, p in pairs])}
    res["examples_of_errors"] = error_examples(pairs)
    return res


def error_examples(pairs: list, n: int = 5) -> list:
    """A mix of mistake kinds, to explain honestly in RESULTS.md."""
    out = []
    for it, p in pairs:
        f = it.get("expected_facts") or {}
        if p["routed"] != it["true_type"]:
            kind = f"routed as {p['routed']}, really {it['true_type']}"
        elif it["true_type"] == "normal" and p["action"] != "explain":
            kind = f"false alarm (risk {p['risk']})"
        elif it["risk"] in WARN_RISKS and p["risk"] not in WARN_RISKS:
            kind = f"missed scam (bot said {p['risk']})"
        elif it["true_type"] == "fake_news" and p.get("fc_verdict") != f.get("factcheck_verdict"):
            kind = f"fact-check: said {p.get('fc_verdict')}, really {f.get('factcheck_verdict')}"
        elif it["true_type"] == "bill_or_letter" and (p.get("amount") != f.get("amount")
                                                      or p.get("due_date") != f.get("due_date")):
            kind = f"bill: read {p.get('amount')} / {p.get('due_date')}, really {f.get('amount')} / {f.get('due_date')}"
        else:
            continue
        out.append({"id": it["id"], "kind": kind, "text": (it.get("text") or p["transcript"])[:160]})
    # one of each kind first, then the rest
    seen, first, rest = set(), [], []
    for e in out:
        k = e["kind"].split(":")[0].split(" (")[0].split(",")[0]
        (rest if k in seen else first).append(e)
        seen.add(k)
    return (first + rest)[:n]


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def _f(x) -> str:
    return "–" if x is None else m.pct(x)


def report(res: dict, used_cache: bool) -> str:
    r, s, fc, b, md, v, a, c = (res[k] for k in ("router", "scam", "factcheck", "bill", "medicine",
                                                  "voice", "alert_policy", "cost_speed"))
    rx = res.get("prescription", {"n": 0, "medicine_recall": None, "fully_read": None, "total_medicines": 0})
    L = [f"# Saathi-Rakshak — evaluation results\n",
         f"{res['n_evaluated']} of {res['n_items']} golden test items evaluated"
         + (f" ({res['n_failed']} failed to run)" if res["n_failed"] else "")
         + (". Claude answers partly from cache: speed and call counts are NOT realistic." if used_cache else "."),
         "", "| Component | Metric | Result | What it means |", "|---|---|---|---|",
         f"| Router | Accuracy | {_f(r['accuracy'])} | Share of messages sent to the right helper |",
         f"| Scam helper | Precision | {_f(s['precision'])} | Of the messages the bot warned about, how many were really risky |",
         f"| Scam helper | Recall | {_f(s['recall'])} | Of the really risky messages, how many the bot warned about |",
         f"| Scam helper | F1 | {_f(s['f1'])} | One number balancing precision and recall |",
         f"| Scam helper | False-alarm rate (normal msgs) | {_f(s['false_alarm_rate'])} | Genuine messages that wrongly got a warning ({s['n_normal']} normal items) |",
         f"| Fact-check | Verdict accuracy | {_f(fc['verdict_accuracy'])} | Known fakes given the right verdict ({fc['n_matchable']} items) |",
         f"| Fact-check | \"Couldn't verify\" accuracy | {_f(fc['couldnt_verify_accuracy'])} | Unknown claims honestly answered \"couldn't verify\" ({fc['n_unverifiable']} items) |",
         f"| Fact-check | Wrong verdicts | {fc['wrong_verdicts']} | A verdict was shown and it was wrong (must be ~0) |",
         f"| Bills | Amount exact | {_f(b['amount_exact'])} | Amount read exactly right ({b['n']} photos) |",
         f"| Bills | Due date exact | {_f(b['due_date_exact'])} | Due date read exactly right |",
         f"| Medicine | Name match | {_f(md['name_match'])} | Medicine name read right ({md['n']} photos) |",
         f"| Medicine | Strength match | {_f(md['strength_match'])} | Strength (e.g. 5 mg) read right |",
         f"| Prescription | Medicine recall | {_f(rx['medicine_recall'])} | Of all medicines the doctor wrote, how many the bot read ({rx['n']} prescriptions, {rx['total_medicines']} medicines) |",
         f"| Prescription | Fully read | {_f(rx['fully_read'])} | Prescriptions where **every** medicine was read |",
         f"| Voice | Word error rate | {_f(v['wer'])} | Share of words heard wrong (lower is better; {v['n']} notes) |",
         f"| Voice | Routing accuracy | {_f(v['routing_accuracy'])} | Voice notes sent to the right helper |",
         f"| Alert policy | Action agreement | {_f(a['action_agreement'])} | Bot's explain / warn / involve-family matches the label |",
         f"| Alert policy | Family alerts per 100 msgs | {a['family_alerts_per_100']:.1f} | How often the family would be disturbed |",
         f"| Cost & speed | Seconds per message | {c['avg_seconds']:.1f} | Average time to answer |",
         f"| Cost & speed | Claude calls per message | {c['avg_claude_calls']:.2f} | Average AI calls (usage cost) |",
         "", "## Router: per type", "", "| Type | Precision | Recall | F1 | n |", "|---|---|---|---|---|"]
    for t, x in r["per_type"].items():
        L.append(f"| {t} | {_f(x['precision'])} | {_f(x['recall'])} | {_f(x['f1'])} | {x['tp'] + x['fn']} |")
    L += ["", "## Router: confusion (rows = true type, columns = bot's choice)", ""]
    cols = sorted({p for row in r["confusion"].values() for p in row})
    L += ["| true \\ bot | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for t, row in r["confusion"].items():
        L.append(f"| {t} | " + " | ".join(str(row.get(c2, 0)) for c2 in cols) + " |")
    L += ["", "## Example errors (and why they matter)", ""]
    if not res["examples_of_errors"]:
        L.append("No errors found in this run.")
    for e in res["examples_of_errors"]:
        L.append(f"- **{e['id']}** — {e['kind']}: “{e['text']}”  \n  _Why it happened:_ (fill in after looking at it)")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", default=str(GOLDEN / "golden_set.jsonl"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--use-cache", action="store_true")
    args = ap.parse_args()

    path = Path(args.golden)
    if not path.exists():
        print(f"❌ {path} not found. Build it first (see docs/LABELLING_GUIDE.md).")
        return 1
    items = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.limit:
        items = items[:args.limit]
    if not args.use_cache:
        llm._cache_get = lambda key: None              # fresh answers: honest speed/cost

    preds = []
    for i, it in enumerate(items, 1):
        try:
            p = run_item(it)
        except Exception as e:                           # one bad item must not stop the run
            p = {"id": it["id"], "error": f"{type(e).__name__}: {e}"}
        preds.append(p)
        status = p.get("error") or f"{p['routed']:<15} risk={p['risk']:<6} {p['seconds']}s"
        print(f"[{i}/{len(items)}] {it['id']:<12} true={it['true_type']:<15} -> {status}")

    res = compute(items, preds)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "results.json").write_text(json.dumps(res, indent=2, ensure_ascii=False, default=str))
    with (RESULTS / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for p in preds:
            f.write(json.dumps(p, ensure_ascii=False, default=str) + "\n")
    md = report(res, args.use_cache)
    (RESULTS / "RESULTS.md").write_text(md, encoding="utf-8")
    print("\n" + md)
    print(f"Saved: {RESULTS}/results.json, RESULTS.md, predictions.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())

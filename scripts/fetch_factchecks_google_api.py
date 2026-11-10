"""Download REAL fact-checks from the Google Fact Check Tools API (planner 5.3, Method A).

Saves data/factchecks/factchecks.jsonl, one fact-check per line:
  claim, rating, normalized_verdict, publisher, publisher_site, url,
  review_date, language, query

Run (needs GOOGLE_FACTCHECK_API_KEY in .env):
    python -m scripts.fetch_factchecks_google_api            # Indian publishers only
    python -m scripts.fetch_factchecks_google_api --max-per-query 100
Then build the search index:
    python -m scripts.build_factcheck_index
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import requests

from src.core import config
from src.helpers.factcheck import load_records, normalize_verdict

API = "https://factchecktools.googleapis.com/v1alpha1/claims:search"

# Topics common in forwards elderly people receive (planner 5.3), in English and Hindi.
QUERIES = {
    "en": ["free recharge", "PM scheme", "WhatsApp message", "bank account closed",
           "new rule", "vaccine", "salt", "currency note", "government job",
           "pension", "RBI", "Aadhaar", "free laptop", "LPG cylinder", "income tax",
           "home remedy", "cancer cure", "heart attack", "earthquake warning",
           "petrol price", "ration card", "free electricity", "500 rupee note",
           "Modi government scheme", "senior citizens", "train ticket", "lockdown",
           "kidney", "diabetes cure", "viral video"],
    "hi": ["फ्री रिचार्ज", "प्रधानमंत्री योजना", "व्हाट्सएप मैसेज", "बैंक खाता बंद",
           "नया नियम", "वैक्सीन", "नमक", "नोट", "सरकारी नौकरी", "पेंशन",
           "आधार", "गैस सिलेंडर", "घरेलू नुस्खा", "कैंसर", "राशन कार्ड",
           "बुजुर्ग", "वायरल वीडियो", "आरबीआई", "मुफ्त बिजली", "लॉकडाउन"],
}

# Indian fact-checkers (IFCN signatories and PIB). Matched against the publisher's site.
INDIAN_SITES = (
    "pib.gov.in", "factly.in", "altnews.in", "boomlive.in", "thequint.com",
    "vishvasnews.com", "newschecker.in", "indiatoday.in", "aajtak.in", "newsmeter.in",
    "factcrescendo.com", "newsmobile.in", "thelogicalindian.com", "digiteye.in",
    "youturn.in", "dfrac.org", "factchecker.in", "telugupost.com", "lighthousejournalism",
    "thip.media", "newsmobile", "indianexpress.com", "thehindu.com", "ndtv.com",
    "timesofindia", "the-quint", "oneindia", "india.com", "bbc.com/hindi",
)


def is_indian(site: str, name: str) -> bool:
    s = f"{site} {name}".lower()
    return any(x in s for x in INDIAN_SITES) or "india" in s


def fetch(query: str, lang: str, key: str, max_items: int) -> list[dict]:
    """All claims for one query (follows pages), politely paced."""
    out, token = [], None
    while len(out) < max_items:
        params = {"query": query, "languageCode": lang, "pageSize": 50, "key": key}
        if token:
            params["pageToken"] = token
        r = requests.get(API, params=params, timeout=30)
        if r.status_code == 429:           # quota: wait and retry once
            time.sleep(10)
            r = requests.get(API, params=params, timeout=30)
        if r.status_code != 200:
            # Never print the URL: it contains the key.
            msg = r.json().get("error", {}).get("message", r.text[:200]) if r.text else ""
            raise RuntimeError(f"API error {r.status_code}: {msg}")
        data = r.json()
        out += data.get("claims", [])
        token = data.get("nextPageToken")
        if not token:
            break
        time.sleep(0.5)
    return out[:max_items]


def to_records(claims: list[dict], lang: str, query: str, indian_only: bool) -> list[dict]:
    recs = []
    for c in claims:
        text = (c.get("text") or "").strip()
        for rev in c.get("claimReview", []):
            pub = rev.get("publisher", {}) or {}
            name, site = pub.get("name", ""), pub.get("site", "")
            url = rev.get("url", "")
            if not text or not url:
                continue
            if indian_only and not is_indian(site, name + " " + url):
                continue
            rating = (rev.get("textualRating") or "").strip()
            recs.append({
                "claim": text,
                "rating": rating,
                "normalized_verdict": normalize_verdict(rating),
                "publisher": name or site,
                "publisher_site": site,
                "url": url,
                "review_date": (rev.get("reviewDate") or "")[:10],
                "language": rev.get("languageCode") or lang,
                "query": query,
            })
    return recs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--max-per-query", type=int, default=50)
    ap.add_argument("--all-publishers", action="store_true",
                    help="keep fact-checkers from every country, not only India")
    args = ap.parse_args()

    key = config.GOOGLE_FACTCHECK_API_KEY
    if not key:
        print("❌ GOOGLE_FACTCHECK_API_KEY is missing in .env (see .env.example).")
        return 1

    # Keep what we already have; add only new (claim, url) pairs.
    existing = load_records()
    seen = {(r["claim"].lower(), r["url"]) for r in existing}
    new = []
    for lang, queries in QUERIES.items():
        for q in queries:
            try:
                claims = fetch(q, lang, key, args.max_per_query)
            except RuntimeError as e:
                print(f"❌ '{q}' ({lang}): {e}")
                if "API key" in str(e) or "403" in str(e):
                    return 1
                continue
            recs = to_records(claims, lang, q, indian_only=not args.all_publishers)
            added = 0
            for r in recs:
                k = (r["claim"].lower(), r["url"])
                if k not in seen:
                    seen.add(k)
                    new.append(r)
                    added += 1
            print(f"  {lang} '{q}': {len(claims)} claims, {added} new kept")
            time.sleep(0.5)

    config.FACTCHECK_FILE.parent.mkdir(parents=True, exist_ok=True)
    with config.FACTCHECK_FILE.open("a", encoding="utf-8") as f:
        for r in new:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    allrecs = existing + new
    counts = {v: sum(r["normalized_verdict"] == v for r in allrecs)
              for v in ("false", "misleading", "true", "unverified")}
    print(f"\n✅ {len(new)} new fact-checks saved ({len(allrecs)} total) -> {config.FACTCHECK_FILE}")
    print("   verdicts:", counts)
    print("Next: python -m scripts.build_factcheck_index")
    return 0


if __name__ == "__main__":
    sys.exit(main())

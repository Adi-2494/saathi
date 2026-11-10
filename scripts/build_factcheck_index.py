"""Build the fact-check search index (planner Phase 8).

data/factchecks/factchecks.jsonl -> embed every CLAIM with a multilingual model
-> store in ChromaDB (data/factchecks/chroma/) with verdict, publisher, URL, date.

Fact-checks whose rating we couldn't map ("unverified") are left out: the bot
must only ever show a clear verdict from a real source.

Run:  python -m scripts.build_factcheck_index
"""
from __future__ import annotations

import hashlib
import shutil
import sys

from src.core import config
from src.helpers import factcheck


def main() -> int:
    recs = factcheck.load_records()
    if not recs:
        print(f"❌ No fact-checks in {config.FACTCHECK_FILE}. "
              "Run: python -m scripts.fetch_factchecks_google_api")
        return 1

    usable, seen = [], set()
    for r in recs:
        verdict = r.get("normalized_verdict") or factcheck.normalize_verdict(r.get("rating", ""))
        claim = (r.get("claim") or "").strip()
        key = claim.lower()
        if verdict == "unverified" or not claim or not r.get("url") or key in seen:
            continue
        seen.add(key)
        usable.append((claim, verdict, r))
    print(f"{len(recs)} records, {len(usable)} usable (clear verdict, unique claim)")

    # Rebuild from scratch so removed/edited records don't linger.
    if config.FACTCHECK_INDEX_DIR.exists():
        shutil.rmtree(config.FACTCHECK_INDEX_DIR)
    client = factcheck.open_client()
    col = client.create_collection(factcheck.COLLECTION, metadata={"hnsw:space": "cosine"})

    print(f"Embedding with {config.EMBED_MODEL} (first run downloads ~470 MB)…")
    batch = 128
    for i in range(0, len(usable), batch):
        chunk = usable[i:i + batch]
        claims = [c for c, _, _ in chunk]
        col.add(
            ids=[hashlib.sha1(c.lower().encode()).hexdigest() for c in claims],
            embeddings=factcheck.embed(claims),
            documents=claims,
            metadatas=[{
                "claim": c, "verdict": v, "rating": r.get("rating", ""),
                "publisher": r.get("publisher", ""), "url": r["url"],
                "review_date": r.get("review_date", ""), "language": r.get("language", ""),
            } for c, v, r in chunk],
        )
        print(f"  {min(i + batch, len(usable))}/{len(usable)}")

    print(f"✅ Index built: {col.count()} fact-checks -> {config.FACTCHECK_INDEX_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

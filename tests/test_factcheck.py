"""Tests for the fact-check helper (Phase 8). No model download, no Claude, no internet:
the vector search and Claude are replaced by fakes."""
import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.bot import messages_hi_en as M
from src.core import config, store
from src.family import linking, notifier
from src.helpers import factcheck as F


# --- rating -> plain verdict ---
@pytest.mark.parametrize("rating,verdict", [
    ("False", "false"), ("Fake", "false"), ("FAKE NEWS", "false"), ("Hoax", "false"),
    ("Partly False", "misleading"), ("Misleading", "misleading"), ("Half True", "misleading"),
    ("Missing Context", "misleading"), ("Altered Video", "misleading"),
    ("True", "true"), ("Correct", "true"), ("Mostly True", "true"),
    ("झूठ", "false"), ("फर्जी", "false"), ("भ्रामक", "misleading"), ("सच", "true"),
    ("", "unverified"), ("Explainer", "unverified"), ("Unproven?", "unverified"),
])
def test_normalize_verdict(rating, verdict):
    assert F.normalize_verdict(rating) == verdict


# --- check(): fakes for the search and Claude ---
def _cand(sim, verdict="false", claim="Government gives free 3 months recharge to all users"):
    return F.Candidate(claim=claim, verdict=verdict, rating=verdict.title(),
                       publisher="PIB Fact Check", url="https://factcheck.example/1",
                       review_date="2025-03-01", similarity=sim)


@pytest.fixture
def fake_index(monkeypatch):
    state = {"cands": [], "answer": None, "calls": 0}
    monkeypatch.setattr(F, "available", lambda: True)
    monkeypatch.setattr(F, "search", lambda text, k=3: state["cands"])

    def ask(prompt, **kw):
        state["calls"] += 1
        return state["answer"]
    monkeypatch.setattr(F.llm, "ask_claude", ask)
    return state


FORWARD = "PM Modi is giving FREE recharge for 3 months to every Indian!! Click here fast"


def test_reworded_forward_gets_real_verdict_and_link(fake_index):
    fake_index["cands"] = [_cand(0.78)]
    fake_index["answer"] = {"match": 1, "same_claim": True, "confidence": 0.9, "reason": "same"}
    r = F.check(FORWARD)
    assert r.status == "match" and r.match.verdict == "false"
    reply = M.factcheck_reply(r)
    assert "FALSE" in reply and "https://factcheck.example/1" in reply and "PIB Fact Check" in reply


def test_unrelated_claim_is_not_sent_to_claude(fake_index):
    fake_index["cands"] = [_cand(0.31)]
    r = F.check("The Taj Mahal is in Agra")
    assert r.status == "no_match" and fake_index["calls"] == 0
    assert "couldn't verify" in M.factcheck_reply(r)


def test_same_topic_but_different_claim_is_not_verified(fake_index):
    fake_index["cands"] = [_cand(0.7)]
    fake_index["answer"] = {"match": 0, "same_claim": False, "confidence": 0.8, "reason": "different"}
    r = F.check("Jio raised recharge prices this month")
    assert r.status == "no_match" and r.match is None


def test_unsure_claude_is_not_enough(fake_index):
    fake_index["cands"] = [_cand(0.7)]
    fake_index["answer"] = {"match": 1, "same_claim": True, "confidence": 0.4}
    assert F.check(FORWARD).status == "no_match"


def test_claude_cannot_point_at_a_claim_that_does_not_exist(fake_index):
    fake_index["cands"] = [_cand(0.7)]
    fake_index["answer"] = {"match": 5, "same_claim": True, "confidence": 0.95}
    assert F.check(FORWARD).status == "no_match"


def test_ai_down_only_near_identical_text_gets_a_verdict(fake_index):
    fake_index["answer"] = {}          # what ask_claude returns when Claude is unavailable
    fake_index["cands"] = [_cand(0.8)]
    assert F.check(FORWARD).status == "no_match"
    fake_index["cands"] = [_cand(0.95)]
    assert F.check(FORWARD).status == "match"


def test_no_database_means_couldnt_verify(monkeypatch):
    monkeypatch.setattr(F, "available", lambda: False)
    r = F.check(FORWARD)
    assert r.status == "unavailable"
    assert M.factcheck_reply(r) == M.FACT_UNVERIFIED


def test_personal_details_are_masked_before_search(fake_index, monkeypatch):
    seen = {}
    monkeypatch.setattr(F, "search", lambda text, k=3: seen.setdefault("t", text) and [])
    F.check("Free recharge! Call 9876543210 now")
    assert "9876543210" not in seen["t"]


def test_reply_never_shows_a_verdict_without_a_link():
    for v in ("false", "misleading", "true"):
        r = F.FactCheckResult("match", match=_cand(0.9, verdict=v))
        assert "https://" in M.factcheck_reply(r)


def test_load_records_skips_broken_lines(tmp_path):
    p = tmp_path / "f.jsonl"
    p.write_text('{"claim": "a"}\nnot json\n\n{"claim": "b"}\n', encoding="utf-8")
    assert [r["claim"] for r in F.load_records(p)] == ["a", "b"]


# --- family alerts: only a CONFIRMED fake, and only if the family opted in ---
@pytest.fixture
def linked(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    linking._wrong_tries.clear()
    code = linking.new_code(1, 10, "Ramesh")
    _, _, link_id = linking.join(code, 2, 20, "Aditi", "Papa")
    store.set_link_status(link_id, "approved")


def _bot():
    bot = MagicMock()
    bot.send_message = AsyncMock()
    return bot


def test_fake_news_not_sent_to_family_by_default(linked):
    bot = _bot()
    r = F.FactCheckResult("match", match=_cand(0.9))
    assert asyncio.run(notifier.fake_news_checked(bot, 1, r)) == 0
    bot.send_message.assert_not_called()


def test_fake_news_sent_when_family_opted_in(linked, monkeypatch):
    monkeypatch.setattr(notifier, "settings_for",
                        lambda uid: {**notifier.policy.DEFAULT_SETTINGS, "fake_news": True})
    bot = _bot()
    assert asyncio.run(notifier.fake_news_checked(bot, 1, F.FactCheckResult("match", match=_cand(0.9)))) == 1
    # "couldn't verify" and TRUE news are never reported as fake
    assert asyncio.run(notifier.fake_news_checked(bot, 1, F.FactCheckResult("no_match"))) == 0
    assert asyncio.run(notifier.fake_news_checked(
        bot, 1, F.FactCheckResult("match", match=_cand(0.9, verdict="true")))) == 0
    assert bot.send_message.call_count == 1


# --- parsing the Google Fact Check API response ---
def test_google_api_records_keep_indian_publishers_and_map_verdicts():
    from scripts.fetch_factchecks_google_api import to_records
    claims = [{"text": "Free recharge for 3 months", "claimReview": [
        {"publisher": {"name": "PIB Fact Check", "site": "pib.gov.in"},
         "url": "https://pib.gov.in/x", "textualRating": "Fake", "reviewDate": "2025-02-03T00:00:00Z"},
        {"publisher": {"name": "Snopes", "site": "snopes.com"},
         "url": "https://snopes.com/x", "textualRating": "False"}]},
        {"text": "", "claimReview": [{"url": "https://boomlive.in/y", "textualRating": "False"}]}]
    recs = to_records(claims, "en", "free recharge", indian_only=True)
    assert len(recs) == 1
    assert recs[0]["normalized_verdict"] == "false" and recs[0]["review_date"] == "2025-02-03"
    assert len(to_records(claims, "en", "q", indian_only=False)) == 2

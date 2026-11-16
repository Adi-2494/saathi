"""QR / refund / APK / fake-shopping scams, and the learning loop. No Claude, no Telegram."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import cv2
import pytest

from src.bot import handlers
from src.core import config, redact, store
from src.helpers import learned_patterns as learned
from src.helpers import scam
from src.router import router
from src.understand import qr
from src.understand.message import Message


def _risk(text, flags=None):
    sig = scam.detect_signals(text, flags or {})
    return scam.rule_risk(sig), {c for c, _ in sig}


# --- the new scam tricks ---
@pytest.mark.parametrize("text,code", [
    ("Sent you 5000 by mistake, scan this QR and enter UPI PIN to receive the refund", "receive_trick"),
    ("paise wapas milenge, bas QR scan karo", "receive_trick"),
    ("To get the cashback, scan the code and enter your pin", "receive_trick"),
    ("Send Rs 1 to verify, then send 2000 and get double back", "test_payment"),
    ("pehle ek rupaya bhejiye", "test_payment"),
    ("Download bit[.]ly [APK file] to redeem reward points", "apk_link"),
    ("install this app from the link to update KYC", "apk_link"),
])
def test_money_tricks_are_high_risk(text, code):
    risk, codes = _risk(text)
    assert code in codes and risk == "high"


def test_fake_shopping():
    risk, codes = _risk("iPhone 15 only ₹999!! limited stock, pay in advance, no COD", {"link": True})
    assert {"too_good_deal", "shop_pressure"} <= codes and risk == "high"
    assert "too_good_deal" in _risk("Flat 90% off on branded watches")[1]


@pytest.mark.parametrize("text", [
    "Rs 2,500.00 debited from A/c XX1234 for UPI payment to BigBasket. Not you? Call 1800 1234",
    "Diwali sale: 20% off on all sarees at our shop till Sunday",
    "Your refund has been processed, it will reach your account in 5 days",
    "Samsung TV for ₹45,999 at Croma this weekend",
    "Beta 1 photo bhejo apni",
])
def test_genuine_messages_are_not_high(text):
    risk, codes = _risk(text)
    assert risk in ("none", "low"), (risk, codes)
    assert not codes & {"receive_trick", "test_payment", "apk_link", "too_good_deal"}


def test_apk_link_is_remembered_after_redaction():
    clean, flags = redact.redact("Update now http://sbi-kyc.in/app/sbi.apk")
    assert "[APK file]" in clean and flags["apk"]
    assert redact.flags_from_redacted(clean)["apk"]
    assert "apk_link" in _risk(clean, flags)[1]


# --- QR codes in photos ---
def _qr_png(tmp_path, payload, name="qr.png"):
    img = cv2.QRCodeEncoder.create().encode(payload)
    img = cv2.resize(img, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    img = cv2.copyMakeBorder(img, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    p = tmp_path / name
    cv2.imwrite(str(p), img)
    return str(p)


def test_upi_qr_is_read_and_payee_masked(tmp_path):
    path = _qr_png(tmp_path, "upi://pay?pa=ramesh123@ybl&pn=Ramesh&am=1&tn=refund")
    text, flags = qr.describe(path)
    assert flags == {"qr": True, "qr_upi": True}
    assert "SENDS money" in text and "₹1" in text and "refund" in text
    clean = redact.redact_text(text)
    assert "ramesh123@ybl" not in clean and "[UPI:personal]" in clean


def test_link_qr_and_no_qr(tmp_path):
    text, flags = qr.describe(_qr_png(tmp_path, "https://sbi-reward.xyz/claim"))
    assert flags.get("qr_link") and "sbi-reward.xyz" in text
    blank = tmp_path / "blank.png"
    cv2.imwrite(str(blank), 255 * __import__("numpy").ones((200, 200), dtype="uint8"))
    assert qr.describe(str(blank)) == ("", {})
    assert qr.describe(str(tmp_path / "missing.png")) == ("", {})


def test_qr_photo_with_refund_story_is_high_and_routed_to_scam():
    text = "Scan to receive your refund\nQR code: UPI PAYMENT code (scanning it SENDS money) to [UPI:personal], amount ₹1"
    flags = {"qr": True, "qr_upi": True}
    assert _risk(text, flags)[0] == "high"
    msg = Message(text=text, input_type="image", language="en", redaction_flags=flags)
    assert router.route_by_rules(msg).type == "scam"


def test_plain_shop_qr_is_not_high():
    text = "Sharma General Store\nQR code: UPI PAYMENT code (scanning it SENDS money) to [UPI:merchant]"
    assert _risk(text, {"qr": True, "qr_upi": True})[0] == "low"


def test_strong_trick_text_routes_to_scam():
    msg = Message(text="Send Rs 1 first, it will be refunded", input_type="text", language="en")
    assert router.route_by_rules(msg).type == "scam"


def test_type_guess_without_claude():
    assert scam.type_from_signals(["test_payment"]) == "qr_refund"
    assert scam.type_from_signals(["apk_link"]) == "malicious_link"
    assert scam.type_from_signals(["too_good_deal"]) == "fake_shopping"


# --- learned patterns ---
@pytest.fixture
def patterns_file(tmp_path, monkeypatch):
    monkeypatch.setattr(learned, "PATTERNS_FILE", tmp_path / "learned.json")
    learned._cache.update(mtime=None, patterns=[])
    return tmp_path / "learned.json"


def test_learned_pattern_is_used_immediately(patterns_file):
    text = "Your electricity meter needs a smart chip upgrade, pay the technician online"
    assert "learned_pattern" not in _risk(text)[1]
    learned.add("smart chip upgrade", "electricity", "a fake 'meter upgrade' trick reported recently")
    risk, codes = _risk(text)
    assert "learned_pattern" in codes
    assert "meter upgrade" in learned.prompt_block()
    learned.add(r"pay the technician\s+online", "electricity", "technicians never ask for online "
                "payment", strength="strong", regex=True)
    assert _risk(text)[0] == "high"
    assert scam.type_from_signals([], text) == "electricity"


def test_bad_regex_is_rejected(patterns_file):
    with pytest.raises(Exception):
        learned.add("([unclosed", "other", "x", regex=True)
    assert not patterns_file.exists()


def test_no_patterns_file_is_fine(patterns_file):
    assert learned.patterns() == [] and learned.prompt_block() == "" and learned.match("x") == []


# --- 👍 / 👎 feedback ---
@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))


def _press(context, data):
    q = SimpleNamespace(data=data, answer=AsyncMock(), edit_message_reply_markup=AsyncMock(),
                        message=SimpleNamespace(reply_text=AsyncMock()))
    update = SimpleNamespace(callback_query=q, effective_user=SimpleNamespace(id=7))
    asyncio.run(handlers.on_feedback_button(update, context))
    return q


def test_thumbs_down_saves_a_lesson_for_review(db):
    context = SimpleNamespace(user_data={})
    kb = handlers._feedback_keyboard(context, {"kind": "scam", "text": "Hello [PHONE]",
                                               "bot_risk": "none", "details": {}})
    token = kb.inline_keyboard[0][1].callback_data.split(":")[1]
    q = _press(context, f"fb:{token}:down")
    rows = store.lessons("pending")
    assert len(rows) == 1 and rows[0]["source"] == "feedback_wrong" and rows[0]["text"] == "Hello [PHONE]"
    assert "1930" in q.message.reply_text.call_args[0][0]
    # the same button again: expired, nothing new saved
    _press(context, f"fb:{token}:down")
    assert len(store.lessons("pending")) == 1


def test_thumbs_up_is_stored_as_confirmed(db):
    context = SimpleNamespace(user_data={})
    kb = handlers._feedback_keyboard(context, {"kind": "fake_news", "text": "x", "bot_risk": "false"})
    _press(context, kb.inline_keyboard[0][0].callback_data)
    assert store.lessons("pending") == [] and len(store.lessons("confirmed")) == 1


def test_only_last_answers_keep_buttons():
    context = SimpleNamespace(user_data={})
    for i in range(handlers._FB_KEEP + 5):
        handlers._feedback_keyboard(context, {"kind": "scam", "text": str(i)})
    assert len(context.user_data["feedback"]) == handlers._FB_KEEP


# --- photos: QR codes are hidden from Claude; "no text" stays empty ---
def test_qr_is_blacked_out_in_the_copy_sent_to_claude(tmp_path):
    import io
    import numpy as np
    from PIL import Image
    from src.understand import ocr
    path = _qr_png(tmp_path, "upi://pay?pa=someone99@ybl&am=1")
    jpeg, n_hidden = ocr.masked_jpeg(path, {"text": [], "left": [], "top": [], "width": [],
                                            "height": [], "block_num": [], "par_num": [],
                                            "line_num": []}, 1.0)
    assert n_hidden >= 1
    masked = cv2.cvtColor(np.array(Image.open(io.BytesIO(jpeg))), cv2.COLOR_RGB2BGR)
    assert cv2.QRCodeDetector().detectAndDecode(masked)[0] == ""   # unreadable now


def test_claude_saying_no_text_gives_empty_text(tmp_path, monkeypatch):
    from src.understand import ocr
    path = _qr_png(tmp_path, "hello")
    monkeypatch.setattr(ocr.llm, "ask_claude_image", lambda *a, **k: "NO_TEXT")
    assert ocr.image_to_text(path) == ""
    monkeypatch.setattr(ocr.llm, "ask_claude_image",
                        lambda *a, **k: "The image you've provided is a QR code, not a document.")
    assert ocr.image_to_text(path) == ""


# --- QR photo routing (deterministic: no OCR, no Claude) ---
def _qr_msg(text, personal=True):
    payee = "[UPI:personal]" if personal else "[UPI:merchant]"
    full = f"{text}\nQR code: UPI PAYMENT code (scanning it PAYS money from your account) to {payee}"
    return Message(text=full, input_type="image", language="en",
                   redaction_flags={"qr": True, "qr_upi": True})


@pytest.mark.parametrize("caption", [
    "Scan to receive your refund of 2000",
    "Aapka prize laga hai, QR scan karke paise pao",
    "Send Rs 1 first, it will be refunded then send more",
    "Cashback ready, scan and enter your UPI PIN to get the money",
])
def test_qr_photo_with_a_story_routes_to_scam(caption):
    assert router.route_by_rules(_qr_msg(caption)).type == "scam"


@pytest.mark.parametrize("caption,personal", [
    ("Sharma General Store - Scan to Pay", False),
    ("Pay here with any UPI app", True),          # a shop with a personal-looking handle
    ("Ola auto - pay your fare here", True),
])
def test_bare_payment_qr_is_not_scam(caption, personal):
    # A payment QR with no "receive / refund / prize" story must not be alarmed,
    # even when the payee handle looks personal.
    assert router.route_by_rules(_qr_msg(caption, personal)).type == "normal"

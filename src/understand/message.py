"""The single `Message` object every input becomes.

Whether the user sends text, a photo, or a voice note, the handlers turn it into
ONE of these. Everything downstream (router, helpers) only deals with a Message,
so it never has to care how the text arrived.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class Message:
    text: str                                  # the (redacted) text / transcript
    input_type: str                            # "text" | "image" | "voice"
    language: str                              # "hi" | "en" | "hinglish" | "unknown"
    file_path: Optional[str] = None            # local file for image/voice, else None
    raw_text: str = ""                         # text BEFORE redaction (never sent to Claude)
    redaction_flags: Dict[str, bool] = field(default_factory=dict)  # scam signals
    # True when the user FORWARDED it from another chat: then it is always
    # something to check, never the user talking to the bot.
    is_forwarded: bool = False

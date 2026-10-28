"""Turn a Telegram voice note into text (Hindi + English) with faster-whisper.

Telegram voice notes are .ogg (Opus). Whisper reads .wav, so we convert with
ffmpeg first, then transcribe. The Whisper model is loaded once and reused.

NOTE: the first time this runs it downloads the 'small' Whisper model
(~0.5 GB), so the very first voice note takes longer.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Tuple

from ..core import config

# Module-level cache of the loaded model (lazy, loaded on first use).
_MODEL = None
_MODEL_SIZE = "small"


def _get_model():
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel  # lazy import

        # int8 on CPU keeps it light enough for a laptop.
        _MODEL = WhisperModel(_MODEL_SIZE, device="cpu", compute_type="int8")
    return _MODEL


def _ogg_to_wav(ogg_path: str) -> str | None:
    """Convert .ogg -> 16kHz mono .wav using ffmpeg. Returns the wav path or None."""
    wav_path = str(Path(tempfile.gettempdir()) / (Path(ogg_path).stem + ".wav"))
    cmd = [
        "ffmpeg", "-y", "-i", ogg_path,
        "-ar", "16000", "-ac", "1",  # 16kHz, mono — what Whisper expects
        wav_path,
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=config.LLM_TIMEOUT_SECONDS
        )
        return wav_path if proc.returncode == 0 and Path(wav_path).exists() else None
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


def _map_lang(code: str) -> str:
    """Map Whisper's language code to our 'hi' / 'en' / 'hinglish'."""
    if code == "hi":
        return "hi"
    if code == "en":
        return "en"
    return code or "unknown"


def transcribe(ogg_path: str) -> Tuple[str, str]:
    """Return (text, language) for a voice note. ('', 'unknown') on failure."""
    try:
        wav = _ogg_to_wav(ogg_path)
        if wav is None:
            return "", "unknown"

        model = _get_model()
        segments, info = model.transcribe(wav, beam_size=1)
        text = " ".join(seg.text.strip() for seg in segments).strip()

        # Clean up the temporary wav.
        try:
            Path(wav).unlink(missing_ok=True)
        except OSError:
            pass

        return text, _map_lang(getattr(info, "language", "") or "")
    except Exception:
        return "", "unknown"

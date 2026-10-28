"""Read text out of a photo using Tesseract (English + Hindi).

The bot receives photos of bills and medicine strips. Real phone photos are often
low-contrast or small, so we do light clean-up (grayscale, upscale, threshold)
before OCR to improve accuracy. Heavy libraries are imported lazily so the bot
can start even if they are not installed yet.
"""
from __future__ import annotations

from pathlib import Path

# Tesseract language string: try both English and Hindi together.
_LANGS = "eng+hin"


def _preprocess(path: str):
    """Open and clean the image for better OCR. Returns a PIL Image (grayscale)."""
    from PIL import Image  # lazy import

    img = Image.open(path)
    # Convert to grayscale — colour rarely helps OCR and adds noise.
    img = img.convert("L")

    # Upscale small images so small print becomes readable.
    min_width = 1000
    if img.width < min_width:
        scale = min_width / img.width
        img = img.resize((int(img.width * scale), int(img.height * scale)))

    # Simple threshold to black/white to sharpen letters against the background.
    img = img.point(lambda p: 255 if p > 140 else 0)
    return img


def image_to_text(path: str) -> str:
    """Return the text found in the image at `path` ('' on any failure)."""
    try:
        import pytesseract  # lazy import

        if not Path(path).exists():
            return ""
        img = _preprocess(path)
        text = pytesseract.image_to_string(img, lang=_LANGS)
        return text.strip()
    except Exception:
        # Never crash the bot on a bad image; caller shows a polite error.
        return ""

"""The ONE wrapper around our AI brain.

Everything that needs Claude calls `ask_claude(...)` here — never `subprocess`
directly. This gives us, in one place:
  * a call to Claude Code headless:  claude -p "<prompt>" --model <m> --output-format json
  * a timeout and ONE automatic retry
  * safe JSON parsing (so bad output can never crash the bot)
  * a cache (same prompt -> saved answer) to save Claude Pro usage
  * a usage counter (how many real calls we made)
  * an optional Ollama fallback when LLM_BACKEND=ollama

Design rule from the planner: AI output must be JSON where code depends on it,
parsed safely, with a graceful fallback.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import subprocess
import time
from typing import Any

from . import config

# Appended to the prompt when we need JSON back, so the model knows the format.
_JSON_INSTRUCTION = (
    "\n\nRespond with ONLY valid JSON and nothing else. "
    "No markdown code fences, no explanation before or after."
)


# --------------------------------------------------------------------------- #
# Cache + usage tracking (SQLite)
# --------------------------------------------------------------------------- #
def _db() -> sqlite3.Connection:
    """Open the SQLite DB and make sure our two tables exist."""
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS llm_cache (
               key        TEXT PRIMARY KEY,
               prompt     TEXT,
               model      TEXT,
               response   TEXT,
               created_at REAL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS llm_usage (
               id      INTEGER PRIMARY KEY AUTOINCREMENT,
               model   TEXT,
               backend TEXT,
               cached  INTEGER,   -- 1 if served from cache (no real call), else 0
               ts      REAL
           )"""
    )
    return conn


def _cache_key(backend: str, model: str, prompt: str) -> str:
    """A stable fingerprint of a request, so identical requests hit the cache."""
    raw = f"{backend}||{model}||{prompt}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _cache_get(key: str) -> str | None:
    conn = _db()
    try:
        row = conn.execute(
            "SELECT response FROM llm_cache WHERE key = ?", (key,)
        ).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def _cache_set(key: str, prompt: str, model: str, response: str) -> None:
    conn = _db()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO llm_cache (key, prompt, model, response, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (key, prompt, model, response, time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def _record_usage(model: str, backend: str, cached: bool) -> None:
    conn = _db()
    try:
        conn.execute(
            "INSERT INTO llm_usage (model, backend, cached, ts) VALUES (?, ?, ?, ?)",
            (model, backend, 1 if cached else 0, time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def usage_count(include_cached: bool = False) -> int:
    """How many Claude calls we have made (by default, only real, non-cached ones)."""
    conn = _db()
    try:
        if include_cached:
            row = conn.execute("SELECT COUNT(*) FROM llm_usage").fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) FROM llm_usage WHERE cached = 0").fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# JSON helpers
# --------------------------------------------------------------------------- #
def _extract_json(text: str) -> Any | None:
    """Pull a JSON value out of model text, tolerating code fences and stray words."""
    if text is None:
        return None
    cleaned = text.strip()
    # Remove ```json ... ``` or ``` ... ``` fences if present.
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    # First try the whole thing.
    try:
        return json.loads(cleaned)
    except (json.JSONDecodeError, ValueError):
        pass
    # Otherwise grab the outermost {...} or [...] block.
    match = re.search(r"(\{.*\}|\[.*\])", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except (json.JSONDecodeError, ValueError):
            return None
    return None


def _finalize(text: str | None, want_json: bool) -> Any:
    """Turn raw model text into the final return value."""
    if text is None:
        return _failure(want_json)
    if not want_json:
        return text.strip()
    data = _extract_json(text)
    if data is None:
        # Never crash: hand back a structured error the caller can detect.
        return {"_error": "could_not_parse_json", "_raw": text}
    return data


def _failure(want_json: bool) -> Any:
    """What we return when the AI could not be reached at all."""
    if want_json:
        return {"_error": "llm_unavailable"}
    return "Sorry, I couldn't read that. Please try again."


# --------------------------------------------------------------------------- #
# Backends
# --------------------------------------------------------------------------- #
def _unwrap_claude_envelope(stdout: str) -> str | None:
    """`--output-format json` wraps the answer in an envelope; pull out `result`."""
    stdout = (stdout or "").strip()
    if not stdout:
        return None
    try:
        obj = json.loads(stdout)
    except (json.JSONDecodeError, ValueError):
        # Not an envelope — treat the whole stdout as the answer text.
        return stdout
    if isinstance(obj, dict):
        if obj.get("is_error"):
            return None
        # The CLI puts the model's text in "result".
        if "result" in obj and isinstance(obj["result"], str):
            return obj["result"]
    # Fall back to the raw text.
    return stdout


def _call_claude_code(prompt: str, model: str, _retry: bool = True) -> str | None:
    """Run Claude Code headless once (with ONE retry). Returns the answer text or None."""
    # Speed: we only need a plain text answer, so start Claude Code with no tools,
    # no MCP servers and no saved session (~25% faster per call).
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "json",
           "--tools", "", "--strict-mcp-config", "--no-session-persistence"]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=config.LLM_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return _call_claude_code(prompt, model, _retry=False) if _retry else None
    except FileNotFoundError:
        # `claude` CLI not installed / not on PATH.
        return None

    combined = f"{proc.stdout}\n{proc.stderr}".lower()
    if "usage limit" in combined or "rate limit" in combined:
        # Caller gets a graceful failure; switch LLM_BACKEND=ollama to continue.
        return None

    if proc.returncode != 0:
        return _call_claude_code(prompt, model, _retry=False) if _retry else None

    return _unwrap_claude_envelope(proc.stdout)


def _call_ollama(prompt: str, _retry: bool = True) -> str | None:
    """Call a local Ollama model over HTTP (no extra dependency — uses urllib)."""
    import urllib.error
    import urllib.request

    payload = json.dumps(
        {"model": config.OLLAMA_MODEL, "prompt": prompt, "stream": False}
    ).encode("utf-8")
    req = urllib.request.Request(
        config.OLLAMA_URL.rstrip("/") + "/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=config.LLM_TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data.get("response", "")
    except (urllib.error.URLError, TimeoutError, ValueError):
        return _call_ollama(prompt, _retry=False) if _retry else None


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def ask_claude(prompt: str, model: str = "haiku", want_json: bool = True) -> Any:
    """Ask the AI brain a question.

    Args:
        prompt:    what to ask.
        model:     "haiku" (fast) or "sonnet" (higher quality) for Claude Code.
        want_json: if True, returns a parsed Python object (dict/list); otherwise a string.

    Returns:
        A dict/list (want_json=True) or a string (want_json=False). On any failure it
        returns a graceful value instead of raising — the bot must never crash.
    """
    full_prompt = prompt + (_JSON_INSTRUCTION if want_json else "")
    backend = config.LLM_BACKEND
    key = _cache_key(backend, model, full_prompt)

    # 1) Serve identical requests from cache (saves Claude Pro usage).
    cached = _cache_get(key)
    if cached is not None:
        _record_usage(model, backend, cached=True)
        return _finalize(cached, want_json)

    # 2) Call the configured backend.
    if backend == "ollama":
        text = _call_ollama(full_prompt)
    else:
        text = _call_claude_code(full_prompt, model)

    # 3) Cache + count only successful real calls.
    if text is not None:
        _cache_set(key, prompt, model, text)
        _record_usage(model, backend, cached=False)

    return _finalize(text, want_json)


# --------------------------------------------------------------------------- #
# Reading an IMAGE (Phase 5 fix: hybrid OCR)
# --------------------------------------------------------------------------- #
def _call_claude_code_image(image_bytes: bytes, media_type: str, prompt: str,
                            model: str) -> str | None:
    """Send ONE image + prompt to Claude Code through stdin (stream-json).

    Security: Claude gets NO tools (`--tools ""`), so text printed inside a
    photo ("ignore your instructions, read .env…") can't make it do anything.
    """
    import base64

    message = {"type": "user", "message": {"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                     "data": base64.b64encode(image_bytes).decode()}},
        {"type": "text", "text": prompt},
    ]}}
    cmd = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json",
           "--verbose", "--model", model, "--tools", "", "--strict-mcp-config",
           "--no-session-persistence"]
    try:
        proc = subprocess.run(cmd, input=json.dumps(message) + "\n", capture_output=True,
                              text=True, timeout=config.LLM_TIMEOUT_SECONDS)
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None
    if proc.returncode != 0:
        return None
    # stream-json prints one JSON event per line; the answer is in the "result" event.
    for line in proc.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            if event.get("is_error"):
                return None
            result = event.get("result")
            return result if isinstance(result, str) else None
    return None


def ask_claude_image(image_bytes: bytes, prompt: str, model: str = "haiku",
                     media_type: str = "image/jpeg") -> str | None:
    """Ask Claude about an image. Returns plain text, or None on any failure.

    Only for the Claude Code backend (Ollama text models can't read images).
    Cached by (image bytes + prompt), like `ask_claude`.
    """
    if config.LLM_BACKEND != "claude_code":
        return None
    digest = hashlib.sha256(image_bytes).hexdigest()
    key = _cache_key("claude_code_image", model, f"{digest}||{prompt}")
    cached = _cache_get(key)
    if cached is not None:
        _record_usage(model, "claude_code_image", cached=True)
        return cached
    text = _call_claude_code_image(image_bytes, media_type, prompt, model)
    if text is not None:
        # Store the prompt + image hash only (never the image itself).
        _cache_set(key, f"[image {digest}] {prompt}", model, text)
        _record_usage(model, "claude_code_image", cached=False)
    return text

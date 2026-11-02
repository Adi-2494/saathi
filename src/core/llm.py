"""The ONE wrapper around our AI brain.

Everything that needs Claude calls `ask_claude(...)` here — never `subprocess`
directly. This gives us, in one place:
  * a call to Claude Code headless:  claude -p "<prompt>" --model <m> --output-format json
  * a timeout and ONE automatic retry
  * safe JSON parsing (so bad output can never crash the bot)
  * a cache (same prompt -> saved answer) to save Claude Pro usage
  * a usage counter (how many real calls we made)
  * an automatic Ollama BACKUP (free, local) when Claude is unavailable, plus
    LLM_BACKEND=ollama to use only Ollama

Design rule from the planner: AI output must be JSON where code depends on it,
parsed safely, with a graceful fallback.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
import subprocess
import time
from typing import Any

from . import config

log = logging.getLogger(__name__)

# Why the last Claude call failed, so the bot can tell users "my AI helper is
# unavailable" instead of a misleading "I couldn't read that". Set by every call:
# None after a success, else "limit" (usage limit), "auth" (logged out) or "error".
_last_failure: dict = {"kind": None, "at": 0.0}
# After a usage limit / logout we skip Claude until this time (unix seconds).
_claude_paused_until: float = 0.0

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
        if _retry:
            return _call_claude_code(prompt, model, _retry=False)
        _note_failure("error", "timed out")
        return None
    except FileNotFoundError:
        _note_failure("error", "`claude` CLI not found on PATH")
        return None

    kind = _failure_kind(proc)
    if kind in ("limit", "auth"):
        # Retrying won't help. Caller fails gracefully; LLM_BACKEND=ollama continues.
        _note_failure(kind, (proc.stdout + proc.stderr)[-300:])
        return None
    if proc.returncode != 0:
        if _retry:
            return _call_claude_code(prompt, model, _retry=False)
        _note_failure("error", (proc.stdout + proc.stderr)[-300:])
        return None

    text = _unwrap_claude_envelope(proc.stdout)
    _note_failure(None if text is not None else "error", "" if text else "error result")
    return text


def _failure_kind(proc: subprocess.CompletedProcess) -> str | None:
    """Classify a Claude Code run: 'limit', 'auth', or None (not one of those)."""
    combined = f"{proc.stdout}\n{proc.stderr}".lower()
    if any(w in combined for w in ("usage limit", "rate limit", "limit reached", "credit balance")):
        return "limit"
    if any(w in combined for w in ("not logged in", "please run /login", "invalid api key",
                                   "authentication", "oauth token", "unauthorized")):
        return "auth"
    return None


def _note_failure(kind: str | None, detail: str = "") -> None:
    global _claude_paused_until
    _last_failure["kind"], _last_failure["at"] = kind, time.time()
    if kind:
        log.warning("Claude call failed (%s): %s", kind, detail.strip().replace("\n", " ")[:300])
    if kind in ("limit", "auth"):
        # Retrying every message would only add seconds of delay: pause Claude.
        _claude_paused_until = time.time() + config.CLAUDE_PAUSE_MINUTES * 60
        log.warning("Claude paused for %d min; using the Ollama backup meanwhile",
                    config.CLAUDE_PAUSE_MINUTES)


def claude_paused() -> bool:
    """True while Claude is paused after a usage limit / logout."""
    return time.time() < _claude_paused_until


def unavailable(within_seconds: float = 120) -> str | None:
    """'limit' / 'auth' / 'error' if the most recent Claude call (in the last
    `within_seconds`) failed, else None. Lets handlers explain WHY a reply is missing."""
    if _last_failure["kind"] and time.time() - _last_failure["at"] <= within_seconds:
        return _last_failure["kind"]
    return None


def _call_ollama(prompt: str, want_json: bool = False, _retry: bool = True) -> str | None:
    """Call the local Ollama model over HTTP (no extra dependency — uses urllib).

    With want_json, Ollama's JSON mode forces syntactically valid JSON, which
    small local models otherwise sometimes break.
    """
    import urllib.error
    import urllib.request

    body = {"model": config.OLLAMA_MODEL, "prompt": prompt, "stream": False,
            "options": {"temperature": 0.2}}
    if want_json:
        body["format"] = "json"
    req = urllib.request.Request(
        config.OLLAMA_URL.rstrip("/") + "/api/generate",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=config.OLLAMA_TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data.get("response") or None
    except urllib.error.HTTPError as exc:
        # e.g. 404 = model not downloaded: retrying won't help.
        log.warning("Ollama error %s (is the model pulled? `ollama pull %s`)",
                    exc.code, config.OLLAMA_MODEL)
        return None
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        if _retry:
            return _call_ollama(prompt, want_json, _retry=False)
        log.warning("Ollama not reachable at %s (is it running? `brew services start ollama`)",
                    config.OLLAMA_URL)
        return None


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def ask_claude(prompt: str, model: str = "haiku", want_json: bool = True,
               cache: bool = True) -> Any:
    """Ask the AI brain a question.

    Args:
        prompt:    what to ask.
        model:     "haiku" (fast) or "sonnet" (higher quality) for Claude Code.
        want_json: if True, returns a parsed Python object (dict/list); otherwise a string.
        cache:     False for health data (prescriptions, medicine lists): the answer
                   is then never saved in the database.

    Returns:
        A dict/list (want_json=True) or a string (want_json=False). On any failure it
        returns a graceful value instead of raising — the bot must never crash.
    """
    full_prompt = prompt + (_JSON_INSTRUCTION if want_json else "")
    backend = config.LLM_BACKEND
    key = _cache_key(backend, model, full_prompt)

    # 1) Serve identical requests from cache (saves Claude Pro usage).
    cached = _cache_get(key) if cache else None
    if cached is not None:
        _record_usage(model, backend, cached=True)
        return _finalize(cached, want_json)

    # 2) Call the configured backend.
    if backend == "ollama":
        text = _call_ollama(full_prompt, want_json)
    else:
        text = None if claude_paused() else _call_claude_code(full_prompt, model)
        if text is None and config.OLLAMA_FALLBACK:
            # Claude unavailable: answer with the free local model instead.
            text = _call_ollama(full_prompt, want_json)
            if text is not None:
                backend, model = "ollama", config.OLLAMA_MODEL
                key = _cache_key(backend, model, full_prompt)
                log.info("answered by the Ollama backup (%s)", model)

    # 3) Cache + count only successful real calls (backup answers are cached
    #    under their own key, so Claude answers again once it's back).
    if text is not None:
        if cache:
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
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        _note_failure("error", type(exc).__name__)
        return None
    kind = _failure_kind(proc)
    if kind or proc.returncode != 0:
        _note_failure(kind or "error", (proc.stdout + proc.stderr)[-300:])
        return None
    # stream-json prints one JSON event per line; the answer is in the "result" event.
    for line in proc.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            result = event.get("result")
            if event.get("is_error") or not isinstance(result, str):
                _note_failure(_failure_kind(subprocess.CompletedProcess([], 1, str(result), "")) or "error",
                              str(result))
                return None
            _note_failure(None)
            return result
    _note_failure("error", "no result event")
    return None


def ask_claude_image(image_bytes: bytes, prompt: str, model: str = "haiku",
                     media_type: str = "image/jpeg") -> str | None:
    """Ask Claude about an image. Returns plain text, or None on any failure.

    Only for the Claude Code backend (Ollama text models can't read images).
    NOT cached: what's read from a photo can be health or personal data
    (prescriptions, bills), and the planner says not to store it.
    """
    if config.LLM_BACKEND != "claude_code":
        return None
    if claude_paused():
        # The local backup model reads text only; photos wait for Claude.
        _last_failure["at"] = time.time()
        return None
    text = _call_claude_code_image(image_bytes, media_type, prompt, model)
    if text is not None:
        _record_usage(model, "claude_code_image", cached=False)
    return text

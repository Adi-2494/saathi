"""Family linking (Phase 7): 6-digit codes, /join, and the elderly user's approval.

Flow:  elder /family -> code (valid 24 h)  ->  member /join <code> [what they call
the elder]  ->  elder taps ✅ Allow  ->  member gets alerts.
Nothing is shared until the elderly user approves (consent).
A 6-digit code can be guessed, so wrong attempts are limited per person.
"""
from __future__ import annotations

import secrets
import time
from typing import Optional, Tuple

from ..core import store

CODE_VALID_SECONDS = 24 * 3600
MAX_WRONG_TRIES = 5
WRONG_TRIES_WINDOW = 3600

# member user id -> timestamps of wrong codes (in memory: enough for a prototype).
_wrong_tries: dict = {}


def new_code(elder_user_id: int, elder_chat_id: int, elder_name: str) -> str:
    """Create (or replace) the elder's 6-digit family code."""
    now = time.time()
    while True:
        code = f"{secrets.randbelow(1_000_000):06d}"   # secrets: not guessable like random
        if not store.code_in_use(code, now):
            break
    store.upsert_family(elder_user_id, elder_chat_id, elder_name, code, now + CODE_VALID_SECONDS)
    return code


def _too_many_tries(member_user_id: int, now: float) -> bool:
    recent = [t for t in _wrong_tries.get(member_user_id, []) if now - t < WRONG_TRIES_WINDOW]
    _wrong_tries[member_user_id] = recent
    return len(recent) >= MAX_WRONG_TRIES


def join(code: str, member_user_id: int, member_chat_id: int, member_name: str,
         elder_label: str) -> Tuple[str, Optional[object], Optional[int]]:
    """Ask to join a family. Returns (status, family row, link id).

    status: ok | too_many_tries | bad_code | own_code | already_linked
    """
    now = time.time()
    if _too_many_tries(member_user_id, now):
        return "too_many_tries", None, None
    fam = store.family_by_code(code.strip(), now) if code.strip().isdigit() else None
    if fam is None:
        _wrong_tries.setdefault(member_user_id, []).append(now)
        return "bad_code", None, None
    if fam["elder_user_id"] == member_user_id:
        return "own_code", fam, None
    if any(l["member_user_id"] == member_user_id for l in store.links_of_elder(fam["elder_user_id"])):
        return "already_linked", fam, None
    link_id = store.add_link(fam["elder_user_id"], member_user_id, member_chat_id,
                             member_name[:40], (elder_label or fam["elder_name"] or "")[:30])
    return "ok", fam, link_id

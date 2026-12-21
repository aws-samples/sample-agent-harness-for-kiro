#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Advisory relay: queue advice that an exit-0 tool hook printed, deliver it at the next prompt.

Problem: on kiro-cli 3.x the output of a PreToolUse/PostToolUse hook that ALLOWS the call is
not shown to the model (see hooks/README.md "Advisory output on V3"). A reminder printed there
is lost. This module keeps it instead:

  capture()          event.py queues the advice per session (deduped, size-capped, locked
                     because tool hooks run in parallel);
  drain_for_prompt() hooks/relay_prompt.py prints the queue to stdout at the next
                     UserPromptSubmit, which the runtime does add to the context;
  drain_for_stop()   hooks marked urgent (config/relay.json "urgent_hooks") come back at Stop
                     as a block decision so the model gets one more turn to act on them.
                     Loop guard: never two continues without a user prompt in between.

OFF BY DEFAULT. The relay only captures when HARNESS_RELAY=1. Whether the runtime really drops
the output and really delivers the drained text depends on the kiro-cli version; the result of
the one live check is in docs/HOOK-RELAY.md. HARNESS_RELAY_DISABLE=1 beats HARNESS_RELAY=1.

Security note: queued text is hook output (which can echo tool input) and it is put into the
model's context. Treat it as untrusted text, like any other injected context. The queue is a
private (0700 directory, 0600 file) JSON file; it is not signed.

Stdlib only, Python 3.9+, POSIX (fcntl). Called by: hooks/lib/event.py (capture),
hooks/relay_prompt.py (drain), tests/test_audit_relay.py.

---
type: code
kind: library
purpose: Per-session queue that carries exit-0 tool-hook advice to the next prompt or Stop
status: active
date: 2026-12-07
pii: none
tags: [scope/hooks]
---
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

# Example values, tune for your runtime.
MAX_ITEM_CHARS = 700
MAX_DELIVERY_CHARS = 3500
MAX_QUEUE_ITEMS = 40
MAX_DELIVERED = 300
STALE_SECONDS = 24 * 3600

HEADER = "[hook advisories raised by tool hooks since your last message; act on any that apply]"
STOP_HEADER = ("[hook advisories raised during this turn. Check your reply against them. If "
               "something needs correcting, correct it; otherwise reply 'Advisories checked, "
               "nothing to change.' and stop.]")
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_SAFE_ID = re.compile(r"[^A-Za-z0-9_.-]")


def enabled() -> bool:
    if os.environ.get("HARNESS_RELAY_DISABLE") == "1":
        return False
    return os.environ.get("HARNESS_RELAY") == "1"


def relay_dir() -> Path:
    env = os.environ.get("HARNESS_RELAY_DIR")
    if env:
        return Path(env)
    log = os.environ.get("HARNESS_LOG_DIR")
    home = os.environ.get("HARNESS_HOME")
    base = Path(log) if log else (Path(home) if home else Path(__file__).resolve().parents[2]) / "logs"
    return base / "relay"


def session_key(session_id: str) -> str:
    """A filename-safe session key, '' if there is none."""
    sid = str(session_id or os.environ.get("KIRO_SESSION_ID") or "")
    return _SAFE_ID.sub("_", sid)[:120]


def is_urgent(hook: str) -> bool:
    """True if config/relay.json lists the hook under "urgent_hooks". Any error: not urgent."""
    try:
        base = os.environ.get("HARNESS_CONFIG_DIR") or os.environ.get("HARNESS_HOME") or \
            str(Path(__file__).resolve().parents[2])
        cfg = json.loads((Path(base) / "config" / "relay.json").read_text(encoding="utf-8"))
        return hook in (cfg.get("urgent_hooks") or [])
    except (OSError, ValueError, AttributeError):
        return False


def _clean(text: str) -> str:
    return _ANSI.sub("", text or "").strip()


def advisory_text(text: str) -> str:
    """Advice from one hook's output, ANSI removed, capped. A bare JSON object is never advice."""
    out = _clean(text)
    if not out:
        return ""
    try:
        if isinstance(json.loads(out), dict):
            return ""
    except ValueError:
        pass
    return out[:MAX_ITEM_CHARS] + (" ..." if len(out) > MAX_ITEM_CHARS else "")


@contextmanager
def _locked_state(key: str) -> Iterator[Dict[str, Any]]:
    d = relay_dir()
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    fd = os.open(str(d / f"{key}.json"), os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(fd, "r+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        raw = fh.read()
        try:
            state = json.loads(raw) if raw.strip() else {}
        except ValueError:
            state = {}
        if not isinstance(state, dict):
            state = {}
        if not isinstance(state.get("items"), list):
            state["items"] = []
        yield state
        fh.seek(0)
        fh.truncate()
        fh.write(json.dumps(state))


def _fingerprint(hook: str, text: str) -> str:
    # Dedupe key only (not a security control); sha256 keeps scanners quiet.
    return hashlib.sha256(f"{hook}\0{text}".encode("utf-8", "replace")).hexdigest()[:16]


def capture(key: str, hook: str, text: str, urgent: bool = False) -> bool:
    """Queue one advisory; True if queued. Deduped against the queue and everything already
    delivered in this session, so a reminder is said once per session, not on every prompt."""
    text = advisory_text(text)
    if not key or not text:
        return False
    fp = _fingerprint(hook, text)
    with _locked_state(key) as st:
        delivered = st.setdefault("delivered", [])
        if fp in delivered or any(i.get("fp") == fp for i in st["items"]):
            return False
        st["items"].append({"hook": hook, "text": text, "urgent": bool(urgent),
                            "ts": time.time(), "fp": fp})
        st["items"] = st["items"][-MAX_QUEUE_ITEMS:]
    return True


def _mark_delivered(st: Dict[str, Any], items: List[Dict[str, Any]]) -> None:
    st["delivered"] = (st.get("delivered", []) + [i.get("fp") or _fingerprint(i["hook"], i["text"])
                                                  for i in items])[-MAX_DELIVERED:]


def _render(header: str, items: List[Dict[str, Any]]) -> str:
    lines, used = [header], len(header)
    for n, i in enumerate(items):
        line = f"- ({i['hook']}) {i['text']}"
        if used + len(line) > MAX_DELIVERY_CHARS:
            lines.append(f"- ... {len(items) - n} more advisories truncated")
            break
        lines.append(line)
        used += len(line)
    return "\n".join(lines)


def _exists(key: str) -> bool:
    return bool(key) and (relay_dir() / f"{key}.json").exists()


def drain_for_prompt(key: str) -> str:
    """All queued advice as prompt context, '' if none. Resets the Stop loop guard."""
    if not _exists(key):
        return ""
    with _locked_state(key) as st:
        items, st["items"] = st["items"], []
        st["continued"] = False
        _mark_delivered(st, items)
    return _render(HEADER, items) if items else ""


def drain_for_stop(key: str) -> str:
    """A JSON block decision carrying URGENT advice, or ''. If the previous Stop already
    continued (no user prompt since), urgent items stay queued for the next prompt."""
    if not _exists(key):
        return ""
    with _locked_state(key) as st:
        urgent = [i for i in st["items"] if i.get("urgent")]
        if not urgent or st.get("continued"):
            return ""
        st["items"] = [i for i in st["items"] if not i.get("urgent")]
        st["continued"] = True
        _mark_delivered(st, urgent)
    return json.dumps({"decision": "block", "reason": _render(STOP_HEADER, urgent)})


def prune(now: Optional[float] = None) -> int:
    """Delete session files idle for over a day. Returns the count."""
    now = now or time.time()
    d = relay_dir()
    n = 0
    for p in d.glob("*.json") if d.exists() else []:
        try:
            if now - p.stat().st_mtime > STALE_SECONDS:
                p.unlink()
                n += 1
        except OSError:
            continue
    return n

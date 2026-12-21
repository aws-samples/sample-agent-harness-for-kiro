# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Call-bound confirm tokens for the outbound gate.

A token approves ONE exact call: it holds the sha256 of the tool name plus the full tool input
(recipients, subject, body and every other argument), a timestamp and the tool name. The gate
accepts it only when the hash of the call it is looking at matches, within ttl_seconds, once.

Flow:
  1. The gate blocks a send and appends {ts, tool, hash, recipients, subject, body_chars} to
     logs/outbound-blocked.jsonl (no body text is logged).
  2. The user says "send it"; `python3 hooks/lib/approve.py --last` writes the bound token.
  3. The agent retries the SAME call; any change to recipients or text needs a new approval.

What this is: a speed bump against mistakes (a wrong recipient, an edited body, a stray retry).
What it is not: a boundary. Any process with shell access, the agent included, can run
approve.py or write the file. See README, Security.
Stdlib only.

---
type: code
kind: lib
purpose: Call-bound confirm tokens for the outbound gate
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/lib]
---
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

import event as ev

BLOCKED_LOG = "outbound-blocked.jsonl"
RECIPIENT_KEYS = ("to", "cc", "bcc", "recipients", "recipient", "channel", "channelId",
                  "channel_id", "user", "userId", "users", "attendees", "email", "emails",
                  "target", "target_id", "conversationId")


def call_hash(tool: str, tool_input: Dict[str, Any]) -> str:
    canon = json.dumps({"tool": tool, "input": tool_input}, sort_keys=True,
                       separators=(",", ":"), default=str)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def summary(tool: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    recips = []
    for k in RECIPIENT_KEYS:
        v = tool_input.get(k)
        if isinstance(v, list):
            recips.extend(str(x) for x in v)
        elif v not in (None, ""):
            recips.append(str(v))
    body = "".join(str(tool_input.get(k) or "") for k in ("body", "text", "content", "message"))
    return {"tool": tool, "recipients": recips[:20],
            "subject": str(tool_input.get("subject") or "")[:120], "body_chars": len(body)}


def record_blocked(tool: str, tool_input: Dict[str, Any]) -> str:
    h = call_hash(tool, tool_input)
    row = dict(summary(tool, tool_input), ts=time.time(), hash=h,
               at=_dt.datetime.now().astimezone().isoformat(timespec="seconds"))
    try:
        fd = os.open(ev.logs_dir() / BLOCKED_LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as fh:  # owner-only: it holds recipients and subjects
            fh.write(json.dumps(row) + "\n")
    except OSError:
        pass
    return h


def last_blocked() -> Optional[Dict[str, Any]]:
    p = ev.logs_dir() / BLOCKED_LOG
    if not p.exists():
        return None
    for line in reversed(p.read_text(encoding="utf-8").splitlines()):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("hash"):
            return row
    return None


def token_path(cfg: Dict[str, Any]) -> Path:
    tc = cfg.get("confirm_token") or {}
    p = os.environ.get(tc.get("path_env", "HARNESS_CONFIRM_TOKEN"))
    if p:
        return Path(p)
    return ev.harness_home() / tc.get("default_path", ".harness/confirm.token")


def write_token(path: Path, h: str, tool: str) -> None:
    ev.write_private(path, json.dumps({"ts": time.time(), "hash": h, "tool": tool}))


def _age_ok(ts: float, ttl: float) -> bool:
    """A token is fresh only when 0 <= age <= ttl: a future-dated token is refused."""
    age = time.time() - ts
    return 0 <= age <= ttl


def check_token(cfg: Dict[str, Any], h: str) -> str:
    """'OK', 'MISSING', 'INVALID', 'STALE', 'UNBOUND' or 'MISMATCH'. Consumes an OK token.

    Consuming is an atomic claim (os.rename to a unique name): of N parallel identical calls
    exactly one wins and gets OK; the others see MISSING."""
    tc = cfg.get("confirm_token") or {}
    ttl = float(tc.get("ttl_seconds", 120))
    p = token_path(cfg)
    try:
        raw = p.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return "MISSING"
    if re.fullmatch(r"\d+(\.\d+)?", raw):  # old style `date +%s`: no binding to the call
        return "UNBOUND" if _age_ok(float(raw), ttl) else "STALE"
    try:
        tok = json.loads(raw)
        ts, th = float(tok["ts"]), str(tok["hash"])
    except (ValueError, KeyError, TypeError):
        return "INVALID"
    if ts != ts or not _age_ok(ts, ttl):  # nan or outside 0..ttl
        return "STALE"
    if th != h:
        return "MISMATCH"
    if tc.get("single_use", True):
        mine = p.with_name(f"{p.name}.claimed.{os.getpid()}.{uuid.uuid4().hex}")
        try:
            os.rename(p, mine)  # atomic: only one caller can move it
        except OSError:
            return "MISSING"
        try:
            mine.unlink()
        except OSError:
            pass
    return "OK"

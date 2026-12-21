#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PreToolUse gate: a weekday named next to a date must be the right weekday.

Three states:
  PASS  - no day/date pair, or every pair agrees                       -> exit 0
  WARN  - a pair is ambiguous (no year and it only matches another year) -> exit 0, note on stderr
  BLOCK - a confidently bound pair is wrong ("Monday, March 24, 2026"
          when that date is a Tuesday)                                   -> exit 2

Only tools listed in gate-tools.json "outbound_text_tools" (plus send/draft tools) are checked.
Recognised shapes: "Tuesday, March 24[, 2026]", "Tue 24 March [2026]", "Tuesday 24th of March",
"Tuesday, 2026-03-24". Numeric dates like 03/04 are skipped (day/month order is ambiguous).

Why: every weekday named next to a date in an outbound message or invite is the right one.
The WARN note is an exit-0 advisory: on kiro-cli 3.x the model sees it only when the advisory
relay is on (HARNESS_RELAY=1, docs/HOOK-RELAY.md); the BLOCK path always works.
Fail closed: any error in this gate blocks (see hooks/lib/event.py).

---
type: code
kind: gate
purpose: PreToolUse gate that checks a weekday named next to a date is the right weekday
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/gates]
---
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "date-check"

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
_DAY = r"(?P<day>mon(?:day)?|tue(?:s|sday)?|wed(?:nesday)?|thu(?:r|rs|rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)\.?"
_MON = r"(?P<mon>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_NUM = r"(?P<num>\d{1,2})(?:st|nd|rd|th)?"
_YEAR = r"(?:,?\s+(?P<year>20\d{2}))?"
PATTERNS = [
    re.compile(rf"\b{_DAY},?\s+{_MON}\s+{_NUM}\b{_YEAR}", re.I),           # Tuesday, March 24, 2026
    re.compile(rf"\b{_DAY},?\s+(?:the\s+)?{_NUM}\s+(?:of\s+)?{_MON}{_YEAR}", re.I),  # Tue 24 March
    re.compile(rf"\b{_DAY},?\s+(?P<iso>(?P<year>20\d{{2}})-(?P<m>\d{{2}})-(?P<d>\d{{2}}))\b", re.I),
]

DEFAULT_TOOLS = ["email_draft", "send_email", "email_send", "email_reply", "post_message",
                 "post_draft", "schedule_message", "create_calendar_event", "calendar_meeting"]


def _day_index(token: str) -> int:
    t = token.lower().rstrip(".")
    for i, d in enumerate(DAYS):
        if d.startswith(t[:3]):
            return i
    raise ValueError(token)


def _month_index(token: str) -> int:
    t = token.lower().rstrip(".")
    for i, m in enumerate(MONTHS):
        if m.startswith(t[:3]):
            return i + 1
    raise ValueError(token)


def today() -> dt.date:
    """Overridable for tests with HARNESS_TODAY=YYYY-MM-DD."""
    import os
    fixed = os.environ.get("HARNESS_TODAY")
    return dt.date.fromisoformat(fixed) if fixed else dt.date.today()


def lint(text: str):
    """Return (blocks, warns) as lists of messages."""
    blocks, warns = [], []
    for pat in PATTERNS:
        for m in pat.finditer(text):
            gd = m.groupdict()
            want = _day_index(gd["day"])
            if gd.get("iso"):
                years = [int(gd["year"])]
                month, day = int(gd["m"]), int(gd["d"])
                explicit = True
            else:
                month, day = _month_index(gd["mon"]), int(gd["num"])
                explicit = bool(gd.get("year"))
                base = today().year
                years = [int(gd["year"])] if explicit else [base, base + 1]
            hits = []
            for y in years:
                try:
                    hits.append((y, dt.date(y, month, day).weekday() == want))
                except ValueError:
                    continue
            if not hits:
                warns.append(f"'{m.group(0)}' is not a real date")
                continue
            if hits[0][1]:
                continue
            actual = DAYS[dt.date(hits[0][0], month, day).weekday()].capitalize()
            if explicit:
                blocks.append(f"'{m.group(0)}': that date is a {actual}")
            elif any(ok for _, ok in hits[1:]):
                warns.append(f"'{m.group(0)}' is a {actual} this year; it only matches next "
                             "year. Add the year to make it unambiguous.")
            else:
                blocks.append(f"'{m.group(0)}': that date is a {actual} (this year and next)")
    return blocks, warns


def decide(e: ev.Event):
    cfg = ev.load_json_config("gate-tools.json", {})
    tools = set(cfg.get("outbound_text_tools") or DEFAULT_TOOLS)
    tools |= set(cfg.get("send_tools") or []) | set(cfg.get("draft_tools") or [])
    if e.tool not in tools:
        return None
    text = e.text_fields()
    if not text:
        return None
    blocks, warns = lint(text)
    if blocks:
        raise ev.Blocked("weekday/date mismatch: " + "; ".join(blocks)
                         + ". Verify the date with a tool (python3 -c 'import datetime ...') "
                           "and fix the text.")
    if warns:
        return "WARN: " + "; ".join(warns)
    return None


if __name__ == "__main__":
    ev.run_gate(NAME, decide, ev.known_tool_names(DEFAULT_TOOLS))

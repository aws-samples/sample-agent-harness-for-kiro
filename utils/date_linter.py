#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Date linter: catch day-of-week / date mismatches in outbound prose.

Three-state contract per finding:
  BLOCK  a confidently bound weekday + date pair whose weekday is wrong
  WARN   a weekday or date that cannot be confidently bound; surfaced, never blocked
  PASS   nothing to verify, or everything agrees
Only BLOCK should drive a hook exit 2: ambiguity warns, it does not block.

Discover, then parse: an explicit regex discovers candidate date spans (ISO, dotted/slash
numeric, "6 October 2026", "October 6, 2026", ordinals, "the 6th of October"); each span is then
parsed with the standard library. A fuzzy parser is never asked to discover dates in free prose
(that over-matches money, versions and quantities). The discover-by-regex approach follows the
MIT-licensed date-spacy project; the code here is original.

Numeric dotted/slash dates default to day-month order (European); pass dmy=False for US order.
A date without a year binds to the anchor year, with a wrap guard (a December date read in
January is last December), so year inference never manufactures a mismatch. Day lists with an
elided month ("Thursday 10 and Friday 11 December") expand the month to every number; switch that
off with HARNESS_DATE_ELISION=0.

Public API:  lint_text(text, anchor_date=None, dmy=True) -> Result (state, findings, blocks,
warns, message()).
CLI: reads stdin, exit 2 on BLOCK, 0 otherwise (warnings on stderr). Stdlib only.
Called by: .kiro/skills/polish-loop/SKILL.md,
brain/knowledgebases/harness/agent-design-standards.md, tests/test_quality_utils.py

---
type: code
kind: cli
purpose: Catch day-of-week and date mismatches in outbound prose
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

DAY_NAMES = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5,
    "sunday": 6, "mon": 0, "tue": 1, "tues": 1, "wed": 2, "weds": 2, "thu": 3, "thur": 3,
    "thurs": 3, "fri": 4, "sat": 5, "sun": 6,
}
WEEKDAY_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
          "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12}
ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
    "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13,
    "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "twenty-first": 21, "twenty-second": 22,
    "twenty-third": 23, "twenty-fourth": 24, "twenty-fifth": 25, "twenty-sixth": 26,
    "twenty-seventh": 27, "twenty-eighth": 28, "twenty-ninth": 29, "thirtieth": 30,
    "thirty-first": 31,
}
RELATIVE = {"today": 0, "tomorrow": 1, "tmrw": 1, "yesterday": -1}
WINDOW = 40  # chars: nearest-binding search window

_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
_ORD = r"(?:" + "|".join(sorted(ORDINALS, key=len, reverse=True)) + r")"
_WD = r"(?:" + "|".join(sorted(DAY_NAMES, key=len, reverse=True)) + r")"
WEEKDAY_RE = re.compile(r"\b(" + _WD[3:-1] + r")\b", re.I)
DATE_RE = re.compile(
    r"(?P<iso>\b20\d{2}-\d{1,2}-\d{1,2}\b)"
    r"|(?P<numeric>\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b)"
    r"|(?P<dmy>\b\d{1,2}(?:st|nd|rd|th)?\s+" + _MON + r"(?:\s*,?\s*\d{4})?)"
    r"|(?P<mdy>\b" + _MON + r"\s+\d{1,2}(?:st|nd|rd|th)?(?:\s*,?\s*\d{4})?)"
    r"|(?P<ord_of>\b" + _ORD + r"\s+of\s+" + _MON + r"(?:\s+\d{4})?)"
    r"|(?P<ord_dmy>\b" + _ORD + r"\s+" + _MON + r"(?:\s+\d{4})?)"
    r"|(?P<mon_ord>\b" + _MON + r"\s+" + _ORD + r"(?:\s+\d{4})?)"
    r"|(?P<the_nth>\bthe\s+\d{1,2}(?:st|nd|rd|th)\b(?:\s+of\s+" + _MON + r")?)",
    re.I,
)
_CONNECTOR = r"(?:,|&|/|-|\u2013|\u2014|\band\b|\bor\b|\bto\b|\bthrough\b|\bthru\b|\buntil\b|\btill\b)"
_NOT_TIME = r"(?!\s*(?::|\.\d|/\d|am\b|pm\b|h\b|hrs?\b|o'?clock))"
BARE_DAY_RE = re.compile(r"\b" + _WD + r",?\s+(\d{1,2})(?:st|nd|rd|th)?\b" + _NOT_TIME
                         + r"(?!(?:st|nd|rd|th)?\s*,?\s*" + _MON + r")", re.I)
LIST_TAIL_RE = re.compile(r"(?:\s*" + _CONNECTOR + r"\s*(?:" + _WD + r",?\s+)?\d{1,2}(?:st|nd|rd|th)?\b)+"
                          r"\s*(" + _MON + r")\b(?:\s*,?\s*(\d{4}))?", re.I)


@dataclass
class Finding:
    state: str              # BLOCK | WARN
    message: str
    span: str = ""
    stated_day: str = ""
    correct_day: str = ""


@dataclass
class Result:
    findings: list = field(default_factory=list)

    @property
    def state(self) -> str:
        s = {f.state for f in self.findings}
        return "BLOCK" if "BLOCK" in s else ("WARN" if "WARN" in s else "PASS")

    @property
    def blocks(self) -> list:
        return [f for f in self.findings if f.state == "BLOCK"]

    @property
    def warns(self) -> list:
        return [f for f in self.findings if f.state == "WARN"]

    def message(self) -> str:
        lines = [f'DATE MISMATCH: "{f.span}" says {f.stated_day} but that date is a {f.correct_day}.'
                 for f in self.blocks]
        lines += [f"DATE WARNING: {f.message}" for f in self.warns]
        return "\n".join(lines)


def _month(tok: str) -> int | None:
    t = tok.lower()
    return MONTHS.get(t[:4]) or MONTHS.get(t[:3])


def _resolve_year(year: int | None, month: int, day: int, anchor: date) -> int:
    if year is not None:
        return year + 2000 if year < 100 else year
    best, best_dist = anchor.year, None
    for y in (anchor.year, anchor.year - 1, anchor.year + 1):
        try:
            dist = abs((date(y, month, day) - anchor).days)
        except ValueError:
            continue
        if best_dist is None or dist < best_dist:
            best, best_dist = y, dist
    return best


def _normalize(span: str) -> str:
    s = span
    for word, num in sorted(ORDINALS.items(), key=lambda kv: -len(kv[0])):
        s = re.sub(r"\b" + re.escape(word) + r"\b", str(num), s, flags=re.I)
    s = re.sub(r"\bthe\s+", " ", s, flags=re.I)
    s = re.sub(r"\s+of\s+", " ", s, flags=re.I)
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip().strip(",").strip()


def parse_span(span: str, anchor: date, dmy: bool = True) -> date | None:
    """A specific calendar day for a discovered span, or None (e.g. "October 2026")."""
    s = _normalize(span)
    m = re.fullmatch(r"(20\d{2})-(\d{1,2})-(\d{1,2})", s)
    try:
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        m = re.fullmatch(r"(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?", s)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            d_, mo = (a, b) if dmy else (b, a)
            return date(_resolve_year(int(m.group(3)) if m.group(3) else None, mo, d_, anchor), mo, d_)
        month = day = year = None
        for t in s.replace(",", " ").split():
            if _month(t):
                month = _month(t)
            elif t.isdigit():
                n = int(t)
                if n > 31:
                    year = n
                elif day is None:
                    day = n
                else:
                    year = n
        if month is None or day is None:
            return None
        return date(_resolve_year(year, month, day, anchor), month, day)
    except ValueError:
        return None


def _find_dates(text: str, anchor: date, dmy: bool) -> list:
    out = []
    for m in DATE_RE.finditer(text):
        d = parse_span(m.group(), anchor, dmy)
        if d is not None:
            out.append((m.start(), m.end(), m.group().strip(), d))
    return out


def _elided(text: str, anchor: date) -> tuple[list, list]:
    expanded, unresolved = [], []
    for m in BARE_DAY_RE.finditer(text):
        tail = LIST_TAIL_RE.match(text, m.end())
        if not tail:
            unresolved.append(m.start())
            continue
        month, day = _month(tail.group(1)), int(m.group(1))
        try:
            d = date(_resolve_year(int(tail.group(2)) if tail.group(2) else None, month, day, anchor),
                     month, day)
        except ValueError:
            unresolved.append(m.start())
            continue
        expanded.append((m.start(1), m.end(1), f"{m.group(1)} {tail.group(1)}", d))
    return expanded, unresolved


def lint_text(text: str, anchor_date: date | None = None, dmy: bool = True,
              elision: bool | None = None) -> Result:
    """Lint free text for day/date mismatches. See the module docstring."""
    result = Result()
    if not text:
        return result
    anchor = anchor_date or datetime.now().date()
    if elision is None:
        elision = os.environ.get("HARNESS_DATE_ELISION", "1") != "0"
    dates = _find_dates(text, anchor, dmy)
    weekdays = [(m.start(), m.end(), m.group(), DAY_NAMES[m.group().lower()])
                for m in WEEKDAY_RE.finditer(text)]
    used_d, used_w = set(), set()
    if elision:
        expanded, unresolved = _elided(text, anchor)
        dates = sorted(dates + expanded, key=lambda t: t[0])
        for i, (ws, _we, wtext, _n) in enumerate(weekdays):
            if ws in unresolved:
                used_w.add(i)
                result.findings.append(Finding("WARN", f'"{wtext}" is followed by a day number with '
                                               "no month; verify it manually", wtext, wtext))
    for rel, delta in RELATIVE.items():
        for rm in re.finditer(r"\b" + rel + r"\b", text, re.I):
            target = anchor + timedelta(days=delta)
            for i, (ws, _we, wtext, wnum) in enumerate(weekdays):
                if i in used_w or abs(ws - rm.start()) > WINDOW:
                    continue
                used_w.add(i)
                if wnum != target.weekday():
                    right = WEEKDAY_FULL[target.weekday()]
                    result.findings.append(Finding("BLOCK", f'"{rel}" is {right} but text says {wtext}',
                                                   f"{rel} ({wtext})", wtext, right))
    for i, (ws, we, wtext, wnum) in enumerate(weekdays):
        if i in used_w:
            continue
        best, best_dist = None, None
        for j, (ds, de, _span, _d) in enumerate(dates):
            if j in used_d:
                continue
            dist = ds - we if ds >= we else (ws - de if ws >= de else 0)
            if dist <= WINDOW and (best_dist is None or dist < best_dist):
                best, best_dist = j, dist
        if best is None:
            continue                       # "see you Monday" with no date: nothing to verify
        used_d.add(best)
        used_w.add(i)
        ds, de, _span, d = dates[best]
        if wnum != d.weekday():
            span = text[min(ws, ds):max(we, de)].strip()
            result.findings.append(Finding("BLOCK", f'"{span}": {wtext} is wrong', span, wtext,
                                           WEEKDAY_FULL[d.weekday()]))
    left_w = [w for i, w in enumerate(weekdays) if i not in used_w]
    left_d = [d for j, d in enumerate(dates) if j not in used_d]
    if left_w and left_d:
        result.findings.append(Finding("WARN", f"{len(left_w)} weekday term(s) and {len(left_d)} "
                                       "date(s) could not be paired; verify day/date alignment."))
    return result


def main() -> int:
    res = lint_text(sys.stdin.read())
    if res.state != "PASS":
        print(res.message(), file=sys.stderr)
    if res.state == "BLOCK":
        print("Verify the day matches the date before sending.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Done check: list the open ledger items a session would abandon if it stopped now.

    python3 utils/done_check.py [--session NAME] [--json] [--today YYYY-MM-DD]
    python3 utils/done_check.py --hook          stop-hook mode (reads the hook event on stdin)
Exit codes: 0 no offender, 1 offenders listed, 3 bad arguments. In --hook mode the exit is 0 (advice only,
printed to stderr) unless config/done_check.json has "enforce": true, then 2 when there are offenders.

An open item the session owns (ledger `session` field, set by `ledger.py open --session NAME`) needs an
honest end state. It is an OFFENDER when:
  - its state is queued or running and it has no park event, or its park date is before today;
  - it is waiting on the user without a recommendation.
Not offenders: done or dropped items, items parked until a date that has not passed, waiting-on-user
items with a recommendation, and items of other sessions. Without --session (and no HARNESS_SESSION)
every open item is checked. Output per offender: id, title, age, what is missing.
Read-only. It never closes, parks or edits an item. Ledger unreadable: exit 3 with the error (fail loud).
Called by: a Stop hook manifest (proposed in the part notes), .kiro/skills/drive-to-done/SKILL.md, tests/test_done_check.py.
Stdlib only.

---
type: code
kind: cli
purpose: Stop-time list of the open ledger items a session owns that have no done, parked or blocked end state
status: active
pii: none
tags: [scope/utils, topic/ledger, topic/drive-to-done]
called_by: [tests/test_done_check.py]
---
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

KIT = Path(__file__).resolve().parents[1]
OPEN_STATES = ("queued", "running", "waiting-on-user")


def load_config() -> dict:
    """config/done_check.json (HARNESS_DONE_CHECK_CONFIG overrides); defaults when absent. Called by: hook_main."""
    p = Path(os.environ.get("HARNESS_DONE_CHECK_CONFIG") or KIT / "config" / "done_check.json")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _age(created: str, now: datetime) -> str:
    try:
        d = datetime.fromisoformat(created)
    except ValueError:
        return "unknown"
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    secs = max(0, int((now - d).total_seconds()))
    return f"{secs // 86400}d" if secs >= 86400 else f"{secs // 3600}h" if secs >= 3600 else f"{secs // 60}m"


def offenders(items: dict, session: str | None, today: str, now: datetime | None = None) -> list[dict]:
    """Items that lack an end state. Called by: main, hook_main."""
    now = now or datetime.now(timezone.utc)
    out = []
    for it in items.values():
        if it.get("state") not in OPEN_STATES:
            continue
        if session and it.get("session") != session:
            continue
        missing = ""
        if it["state"] == "waiting-on-user":
            if not it.get("recommendation"):
                missing = "waiting on you without a recommendation"
        else:
            until = (it.get("park") or {}).get("until", "")
            if not it.get("park"):
                missing = "no end state: not done, parked or blocked"
            elif until and until < today:
                missing = f"parked until {until}, which has passed"
            elif not until:
                missing = "parked without a resume date"
        if missing:
            out.append({"id": it["id"], "title": it.get("title", ""), "age": _age(it.get("created", ""), now),
                        "missing": missing})
    return sorted(out, key=lambda x: x["id"])


def render(found: list[dict]) -> str:
    """Plain text, one line per offender. Called by: main, hook_main."""
    return "\n".join(f"{o['id']}  {o['title'][:70]}  (age {o['age']}): {o['missing']}" for o in found)


def hook_main() -> int:
    """Stop-hook entry: advice on stderr; exit 2 only with enforce true. Called by: main (--hook)."""
    session = os.environ.get("HARNESS_SESSION") or None
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        ev = json.loads(raw) if raw.strip() else {}
        session = session or (ev.get("session_id") if isinstance(ev, dict) else None) or None
        found = offenders(ledger.items(), session, date.today().isoformat())
    except (OSError, ValueError):
        return 0  # advice must never wedge a stop
    if not found:
        return 0
    print("done_check: items with no end state (finish, park or block them):\n" + render(found), file=sys.stderr)
    return 2 if load_config().get("enforce") is True else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="done_check")
    ap.add_argument("--session", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--today", default=None)
    ap.add_argument("--hook", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    if a.hook:
        return hook_main()
    today = a.today or date.today().isoformat()
    try:
        date.fromisoformat(today)
        found = offenders(ledger.items(), a.session or os.environ.get("HARNESS_SESSION") or None, today)
    except (OSError, ValueError) as e:
        print(f"done_check: {e}", file=sys.stderr)
        return 3
    if a.json:
        print(json.dumps({"offenders": found}, indent=2))
    elif found:
        print(render(found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

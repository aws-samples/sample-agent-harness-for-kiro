# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Expiring lane switches: "pause this lane for a while", and it ends by itself.

A switch is a file <home>/.harness/switches/<name>.off holding JSON
{"until": <epoch seconds or null>, "by": ..., "reason": ..., "set": <epoch seconds>}.
  * file missing                      -> the lane is ON
  * file present, `until` in the past -> the file is deleted when read, the lane is ON
  * file present, `until` in future or null -> OFF
  * file unreadable, malformed, or `until` not a number -> OFF (fail closed)
  * name that is not a plain word (path tricks, empty)  -> OFF (fail closed)
A switch only ever removes behaviour. It is NOT the HOLD file (hooks/lib/hold.py): HOLD never
expires and has no `until`, because a stop that ends by itself is a different promise from a
stop that needs a person to lift it.

CLI (a person runs it from a shell):
  python3 hooks/lib/switch.py status
  python3 hooks/lib/switch.py off NAME [--hours N | --until ISO] [--reason TEXT]
  python3 hooks/lib/switch.py on NAME      # or: on all
`--until` takes an ISO time ("2026-03-01T08:00:00+00:00"; no zone means UTC). Without --hours or
--until the switch stays off until someone runs `on`.

Called by: hooks/scheduled_agent_gate.py (switch named after the agent, or "scheduled-agent"),
tests/test_switch.py, and the CLI above. Other scheduled lanes can call is_off("their-name").
Honest limit: an agent with a shell can run this CLI or delete the files too. Switches stop
mistakes and runaway loops; deny writes to .harness/ in the agent's permissions for more.
Stdlib only.

---
type: code
kind: library
purpose: Per-lane off switches with an expiry; expired switches remove themselves, unreadable ones count as off
status: draft
pii: none
date: 2026-12-07
tags: [scope/hooks, scope/safety]
called_by: [hooks/scheduled_agent_gate.py]
---
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import event as ev  # noqa: E402

SWITCH_REL = Path(".harness") / "switches"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def switch_dir(root=None) -> Path:
    return Path(root if root is not None else ev.harness_home()) / SWITCH_REL


def _path(name: str, root=None) -> Path | None:
    if not isinstance(name, str) or not NAME_RE.match(name) or name.endswith(".off") or ".." in name:
        return None
    return switch_dir(root) / f"{name}.off"


def _read(p: Path):
    """Return (state, meta): state is 'missing', 'ok' or 'bad'."""
    try:
        raw = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return "missing", None
    except OSError:
        return "bad", None
    try:
        meta = json.loads(raw)
    except ValueError:
        return "bad", None
    if not isinstance(meta, dict):
        return "bad", None
    until = meta.get("until")
    if until is not None:
        if isinstance(until, bool) or not isinstance(until, (int, float)) or not math.isfinite(until):
            return "bad", None
    return "ok", meta


def is_off(name: str, now: float | None = None, root=None) -> bool:
    """True while the switch is in force. Removes an expired file. Never raises: any
    unexpected error counts as OFF (fail closed)."""
    try:
        p = _path(name, root)
        if p is None:
            return True
        state, meta = _read(p)
        if state == "missing":
            return False
        if state == "bad":
            return True
        now = time.time() if now is None else now
        until = meta.get("until")
        if until is not None and now >= until:
            # Delete only if the file is still the one we judged expired: another process may
            # have just written a fresh switch under the same name.
            state2, meta2 = _read(p)
            if state2 == "missing":
                return False
            if state2 == "ok" and meta2 == meta:
                try:
                    p.unlink()
                except FileNotFoundError:
                    pass
                return False
            return is_off_value(state2, meta2, now)
        return True
    except Exception:  # noqa: BLE001  fail closed
        return True


def is_off_value(state: str, meta, now: float) -> bool:
    if state == "missing":
        return False
    if state == "bad":
        return True
    until = meta.get("until")
    return not (until is not None and now >= until)


def set_off(name: str, until: float | None = None, by: str = "operator", reason: str = "",
            root=None, now: float | None = None) -> Path:
    p = _path(name, root)
    if p is None:
        raise ValueError(f"bad switch name {name!r}: use letters, digits, '.', '_' or '-'")
    now = time.time() if now is None else now
    if until is not None and (not math.isfinite(until) or until <= now):
        raise ValueError("the expiry must be in the future")
    ev.write_private(p, json.dumps({"until": until, "by": str(by)[:60], "reason": str(reason)[:200],
                                    "set": now}))
    return p


def set_on(name: str, root=None) -> bool:
    p = _path(name, root)
    if p is None:
        raise ValueError(f"bad switch name {name!r}")
    try:
        p.unlink()
        return True
    except FileNotFoundError:
        return False


def set_all_on(root=None) -> int:
    n = 0
    d = switch_dir(root)
    if not d.is_dir():
        return 0
    for p in d.glob("*.off"):
        try:
            p.unlink()
            n += 1
        except FileNotFoundError:
            pass
    return n


def status(root=None, now: float | None = None) -> list[dict]:
    """One row per switch file that is still in force (expired ones are removed on the way)."""
    rows = []
    d = switch_dir(root)
    if not d.is_dir():
        return rows
    for p in sorted(d.glob("*.off")):
        name = p.name[:-4]
        if not is_off(name, now, root):
            continue
        state, meta = _read(p)
        meta = meta or {}
        rows.append({"name": name, "until": meta.get("until"), "by": meta.get("by", ""),
                     "reason": meta.get("reason", ""), "readable": state == "ok"})
    return rows


def parse_until(text: str) -> float:
    dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _opt(argv: list, flag: str):
    if flag not in argv:
        return None
    i = argv.index(flag)
    if i + 1 >= len(argv):
        raise ValueError(f"{flag} needs a value")
    return argv[i + 1]


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    root = ev.harness_home()
    cmd = argv[0] if argv else "status"
    try:
        if cmd == "status":
            rows = status(root)
            if not rows:
                print("no switches are off")
            for r in rows:
                until = (f"until {datetime.fromtimestamp(r['until'], timezone.utc):%Y-%m-%d %H:%M} UTC"
                         if r["until"] is not None else "until switched on")
                flag = "" if r["readable"] else " (unreadable file, counts as off)"
                print(f"{r['name']}: OFF {until}{flag} {r['reason']}".rstrip())
            return 0
        if cmd == "on" and len(argv) >= 2:
            if argv[1] == "all":
                print(f"switched on: {set_all_on(root)} switch(es) removed")
            else:
                print(f"{argv[1]}: on" if set_on(argv[1], root) else f"{argv[1]}: was not off")
            return 0
        if cmd == "off" and len(argv) >= 2:
            hours, until_txt = _opt(argv, "--hours"), _opt(argv, "--until")
            if hours is not None and until_txt is not None:
                raise ValueError("use --hours or --until, not both")
            until = None
            if hours is not None:
                h = float(hours)
                if not math.isfinite(h) or h <= 0:
                    raise ValueError("--hours must be a positive number")
                until = time.time() + h * 3600
            elif until_txt is not None:
                until = parse_until(until_txt)
            set_off(argv[1], until, reason=_opt(argv, "--reason") or "", root=root)
            when = (f"until {datetime.fromtimestamp(until, timezone.utc):%Y-%m-%d %H:%M} UTC"
                    if until is not None else "until switched on")
            print(f"{argv[1]}: off {when}")
            return 0
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())

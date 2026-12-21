#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Three plainly named controls: factory, assistant, everything. One CLI, one status table.

  controls.py factory|assistant|everything on|off|status [--hours N | --until ISO] [--reason T]
  controls.py status

Each control is an expiring switch from hooks/lib/switch.py: `factory` (the scheduled build agents
that mark themselves "group": "factory" in config/scheduled-agent.json), `assistant` (the chat
assistant; every utils/assistant CLI checks it first) and `everything` (both). `everything off` sets
factory first, then assistant; `everything on` clears assistant first, so the helper that reports
problems returns before the build agents. `status` prints `# | control | state | until | by | reason`
and a last row for HOLD (hooks/lib/hold.py), the manual stop on outbound sends. The `everything` row is
on only when both are on.
Turning a control on never touches HOLD. If HOLD is set, `on` still switches the control on and prints
"HOLD is set; a person must run hold.py off".
Exit: 0 done, 1 a single control could not be changed, 2 usage, 4 partial (one of the two for everything).
Config: controls.honour_hold_for_assistant (default false) makes assistant entry points also stop while HOLD exists.
Each change is appended to logs/controls-audit.jsonl (control, action, result, order of calls).
Honest limits: the switches stop new work, not running processes; an agent with a shell can run this CLI,
so deny writes to .harness/ in agent permissions for more. Unreadable switch files count as off (switch.py).
Called by: people from a shell, tests/test_controls.py. Stdlib only.

---
type: code
kind: cli
purpose: Named on/off controls for the factory, the assistant and both, with a status table that shows the send hold
status: draft
pii: none
tags: [scope/safety, scope/assistant]
called_by: [hooks/scheduled_agent_gate.py]
---
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "hooks" / "lib"))
import event as ev  # noqa: E402
import hold  # noqa: E402
import switch  # noqa: E402

PARTS = {"factory": ("factory",), "assistant": ("assistant",), "everything": ("factory", "assistant")}
HOLD_NOTICE = "HOLD is set; a person must run hold.py off"


def _audit(root, control, action, ok, detail=""):
    try:
        with ev.open_private_append(ev.logs_dir() / "controls-audit.jsonl") as fh:
            fh.write(json.dumps({"ts": time.time(), "control": control, "action": action, "ok": ok,
                                 "detail": detail[:120]}) + "\n")
    except OSError:
        pass


def apply(name, action, root, until=None, reason="", now=None):
    """Change one control. Returns [(switch, ok, error)] in the order the switches were touched."""
    if name not in PARTS or action not in ("on", "off"):
        raise ValueError(f"unknown control or action: {name!r} {action!r}")
    order = PARTS[name] if action == "off" else tuple(reversed(PARTS[name]))
    out = []
    for sw in order:
        try:
            if action == "off":
                switch.set_off(sw, until=until, by="controls.py", reason=reason, root=root, now=now)
            else:
                switch.set_on(sw, root)
            out.append((sw, True, ""))
        except (OSError, ValueError) as exc:
            out.append((sw, False, f"{type(exc).__name__}: {exc}"))
        _audit(root, name, f"{sw} {action}", out[-1][1], out[-1][2])
    return out


def _until_text(u):
    if u is None:
        return "until switched on"
    return datetime.fromtimestamp(u, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def status_rows(root, now=None):
    rows = {r["name"]: r for r in switch.status(root, now)}
    out = []
    for n in ("factory", "assistant"):
        r = rows.get(n)
        out.append({"control": n, "state": "off" if r or switch.is_off(n, now, root) else "on",
                    "until": _until_text(r["until"]) if r else "-", "by": (r or {}).get("by") or "-",
                    "reason": (r or {}).get("reason") or "-"})
    both = all(r["state"] == "on" for r in out)
    out.append({"control": "everything", "state": "on" if both else "off", "until": "-", "by": "-",
                "reason": "-" if both else "at least one control is off"})
    held = hold.is_held(root)
    age = hold.age_text(root) if held else ""
    out.append({"control": "HOLD (sends stopped)", "state": "on" if held else "off", "until": "-", "by": "-",
                "reason": (f"{hold.reason(root) or 'no reason recorded'} ({age or 'age unknown'})") if held else "-"})
    return out


def status_table(root, now=None) -> str:
    lines = ["# | control | state | until | by | reason"]
    for i, r in enumerate(status_rows(root, now), 1):
        lines.append(f"{i} | {r['control']} | {r['state']} | {r['until']} | {r['by']} | {r['reason']}")
    return "\n".join(lines)


def main(argv=None, root=None, now=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    root = Path(root) if root is not None else ev.harness_home()
    ap = argparse.ArgumentParser(prog="controls")
    ap.add_argument("control")
    ap.add_argument("action", nargs="?")
    ap.add_argument("--hours", type=float, default=None)
    ap.add_argument("--until", default=None)
    ap.add_argument("--reason", default="")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    if a.control == "status" and a.action is None:
        print(status_table(root, now))
        return 0
    if a.control not in PARTS or a.action not in ("on", "off", "status"):
        print("usage: controls.py factory|assistant|everything on|off|status [--hours N | --until ISO] "
              "[--reason T]  |  controls.py status", file=sys.stderr)
        return 2
    if a.action == "status":
        print(status_table(root, now))
        return 0
    until = None
    t0 = time.time() if now is None else now
    try:
        if a.hours is not None and a.until is not None:
            raise ValueError("use --hours or --until, not both")
        if a.hours is not None:
            if not math.isfinite(a.hours) or a.hours <= 0:
                raise ValueError("--hours must be a positive number")
            until = t0 + a.hours * 3600
        elif a.until is not None:
            until = switch.parse_until(a.until)
        if a.action == "on" and (a.hours is not None or a.until is not None):
            raise ValueError("--hours and --until only go with off")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    results = apply(a.control, a.action, root, until, a.reason, now)
    for sw, ok, err in results:
        print(f"{sw}: {a.action}" + ("" if ok else f" FAILED ({err})"))
    if a.action == "on" and hold.is_held(root):
        print(HOLD_NOTICE)
    failed = [sw for sw, ok, _ in results if not ok]
    if not failed:
        return 0
    return 4 if (a.control == "everything" and len(failed) < len(results)) else 1


if __name__ == "__main__":
    sys.exit(main())

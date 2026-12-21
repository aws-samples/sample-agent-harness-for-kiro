# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Daily unit cap that fails closed.

charge(root, units, cap) adds units to today's counter (.harness/budget-YYYY-MM-DD.json) and
returns True, or returns False without charging when it would pass the cap. A missing counter
starts at 0; a corrupt, unreadable or non-numeric one means REFUSE (never reset to zero).
A new day uses a new file. HARNESS_TODAY (YYYY-MM-DD) overrides the date for tests.

Called by: hooks/outbound_gate.py when gate-tools.json sets "daily_send_cap" (absent = off).
Stdlib only.

---
type: code
kind: lib
purpose: Daily unit cap for sends that fails closed
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/lib]
---
"""
from __future__ import annotations

import datetime as _dt
import json
import os
from pathlib import Path

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
import event as ev  # noqa: E402

try:
    import fcntl
except ImportError:  # non-POSIX: no lock, still atomic replace
    fcntl = None


def today() -> str:
    return os.environ.get("HARNESS_TODAY") or _dt.date.today().isoformat()


def counter_path(root) -> Path:
    return Path(root) / ".harness" / f"budget-{today()}.json"


def used(root) -> int:
    """Units used today. Raises ValueError/OSError when the counter is unreadable or corrupt."""
    p = counter_path(root)
    if not p.exists():
        return 0
    n = json.loads(p.read_text(encoding="utf-8"))["used"]
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("counter is not a non-negative integer")
    return n


def peek(root, units: int, cap: int) -> bool:
    """True when `units` would still fit under `cap`. Does not charge. Fails closed (False) on any
    unreadable or corrupt counter."""
    try:
        if isinstance(units, bool) or int(units) != units or units < 0 or int(cap) < 0:
            return False
        return used(root) + int(units) <= int(cap)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def charge(root, units: int, cap: int) -> bool:
    try:
        if isinstance(units, bool) or int(units) != units or units < 0 or int(cap) < 0:
            return False
        p = counter_path(root)
        p.parent.mkdir(parents=True, exist_ok=True)
        lk = ev.lock_file(root, ".budget.lock")
        try:
            if fcntl:
                fcntl.flock(lk, fcntl.LOCK_EX)
            n = used(root)
            if n + int(units) > int(cap):
                return False
            ev.write_private(p, json.dumps({"used": n + int(units), "cap": int(cap)}))
        finally:
            os.close(lk)
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False

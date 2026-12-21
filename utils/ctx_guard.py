#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Context-tier guard: turn a context percent into a tier and ONE advisory line per crossing.

    python3 utils/ctx_guard.py PCT [--session ID]   print the advisory line when a tier was newly
                                                    crossed, print nothing otherwise; exit 0
    python3 utils/ctx_guard.py PCT --tier           print ok, warn or act (no state change)

Tiers (config/ctx.json, example values): warn at 70 percent, act at 85. A tier fires once when the
percent first reaches it. It re-arms only after the percent falls "rearm_points" (example: 10)
below the tier, so a reading that wobbles around 70 does not repeat itself, and a real drop (a
compaction) starts fresh. If several tiers are crossed at once, only the highest one speaks.
A reading that is missing, not a number or outside 0..100 never fires and never resets.
State: .harness/ctx-guard.json, keyed by session id (HARNESS_HOME overrides the root). An
unreadable state file counts as empty (the guard may then repeat a line, never hide one).
Advisory only: it never compacts, never blocks. Where the percent comes from is up to the caller
(a status line, a log reader); this module only judges the number.
Called by: smoke.py (check "ctx_guard"), README "One session to run them all", tests/test_ctx_guard.py.
Stdlib only.

---
type: code
kind: cli
purpose: Fire-once context tier advisory (ok, warn, act) with a re-arm margin and per-session state
status: active
pii: none
tags: [scope/utils, topic/master-session, topic/context]
---
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
DEFAULTS = {"tiers": {"warn": 70, "act": 85}, "rearm_points": 10,
            "lines": {"warn": "[CTX {pct}%] Write down what is open and plan to compact at the next milestone.",
                      "act": "[CTX {pct}%] Compact now: write the handoff note first."}}
_SID = re.compile(r"[^A-Za-z0-9._-]")


def config() -> dict:
    """Config with defaults. Invalid tiers (not numbers, warn >= act) fall back to the defaults. Called by: check."""
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        c = json.loads((ROOT / "config" / "ctx.json").read_text(encoding="utf-8"))
        t = c["tiers"]
        w, a = float(t["warn"]), float(t["act"])
        if 0 < w < a <= 100:
            cfg["tiers"] = {"warn": w, "act": a}
        r = float(c.get("rearm_points", 10))
        if 0 <= r <= 50:
            cfg["rearm_points"] = r
        for k in ("warn", "act"):
            if isinstance(c.get("lines", {}).get(k), str):
                cfg["lines"][k] = c["lines"][k][:200]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return cfg


def valid(pct) -> float | None:
    """The percent as a float, or None if it is not a finite number in 0..100. Called by: tier, check."""
    try:
        v = float(pct)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and 0 <= v <= 100 else None


def tier(pct, cfg: dict | None = None) -> str:
    """ok, warn or act. A bad reading is ok. Called by: main, check."""
    v, t = valid(pct), (cfg or config())["tiers"]
    if v is None:
        return "ok"
    return "act" if v >= t["act"] else "warn" if v >= t["warn"] else "ok"


def decide(pct, fired: list[str], cfg: dict) -> tuple[str | None, list[str]]:
    """Pure: (line or None, new fired list). Called by: check, tests."""
    v = valid(pct)
    if v is None:
        return None, fired
    t, margin = cfg["tiers"], cfg["rearm_points"]
    keep = [n for n in fired if n in t and v >= t[n] - margin]
    new = [n for n in ("warn", "act") if v >= t[n] and n not in keep]
    if not new:
        return None, keep
    return cfg["lines"][new[-1]].format(pct=int(v)), keep + new


def _state_path() -> Path:
    return ROOT / ".harness" / "ctx-guard.json"


def check(pct, session: str = "default") -> str | None:
    """Advisory line for this reading or None; updates the state file. Called by: main."""
    sid = _SID.sub("_", str(session))[:64] or "default"
    p = _state_path()
    try:
        st = json.loads(p.read_text(encoding="utf-8"))
        st = st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        st = {}
    prev = st.get(sid)
    prev = [x for x in prev if isinstance(x, str)] if isinstance(prev, list) else []
    line, fired = decide(pct, prev, config())
    if fired != prev:
        st[sid] = fired
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(st), encoding="utf-8")
            os.replace(tmp, p)
        except OSError:
            pass
    return line


def main(argv: list[str]) -> int:
    """CLI. Called by: __main__, smoke.py."""
    args = [a for a in argv if not a.startswith("--")]
    if not args or valid(args[0]) is None:
        print("usage: ctx_guard.py PCT(0..100) [--session ID] [--tier]", file=sys.stderr)
        return 2
    if "--tier" in argv:
        print(tier(args[0]))
        return 0
    sess = argv[argv.index("--session") + 1] if "--session" in argv and argv.index("--session") + 1 < len(argv) else "default"
    line = check(args[0], sess)
    if line:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

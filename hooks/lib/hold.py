# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""HOLD file: a manual stop switch for every outbound send.

While <home>/.harness/HOLD exists, the outbound gate refuses every send-class call (drafts and
reads still pass). A person sets and clears it from a shell:

  python3 hooks/lib/hold.py on "reason text"
  python3 hooks/lib/hold.py off
  python3 hooks/lib/hold.py status        # exit 0 = HELD, 1 = not held (inverted vs many CLIs:
                                          # 0 means "the hold is on", not "all is well")

Called by: hooks/outbound_gate.py (is_held only; the gate has no code path that releases) and
the CLI above. release() exists for the CLI. The file is created at run time, so it is not part
of the install hash that hooks/lib/integrity.py guards; this module and the gate are.
Honest limit: an agent with a shell can run this CLI too. HOLD stops mistakes and runaway
loops; deny writes to .harness/ in your agent's permissions if you need more.
Pause for a while instead: hooks/lib/switch.py has per-lane switches with an expiry. HOLD
deliberately has no `until` and never expires; only a person lifts it.
Stdlib only.

---
type: code
kind: lib
purpose: HOLD file, a manual stop switch for every outbound send
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/lib]
---
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
import event as ev  # noqa: E402

HOLD_REL = Path(".harness") / "HOLD"


def hold_path(root) -> Path:
    return Path(root) / HOLD_REL


def is_held(root) -> bool:
    """True when the HOLD file exists. Any odd state (dangling link, directory) counts as held."""
    return os.path.lexists(hold_path(root))


def reason(root) -> str:
    try:
        return str(json.loads(hold_path(root).read_text(encoding="utf-8")).get("reason", ""))
    except (OSError, ValueError, AttributeError):
        return ""


def age_text(root) -> str:
    """'3 h ago' style age of the hold ('' when unknown)."""
    try:
        ts = float(json.loads(hold_path(root).read_text(encoding="utf-8")).get("ts"))
    except (OSError, ValueError, AttributeError, TypeError):
        return ""
    secs = max(0, time.time() - ts)
    if secs < 90:
        return f"{int(secs)} s ago"
    if secs < 5400:
        return f"{round(secs / 60)} min ago"
    if secs < 172800:
        return f"{round(secs / 3600)} h ago"
    return f"{round(secs / 86400)} days ago"


def describe(root) -> str:
    """'set 3 h ago: <reason>' for refusal messages."""
    when, why = age_text(root), reason(root)
    return f"set {when or 'at an unknown time'}: {why or 'no reason recorded'}"


def hold(root, why: str = "") -> Path:
    p = hold_path(root)
    ev.write_private(p, json.dumps({"reason": str(why)[:200], "ts": time.time()}))
    return p


def release(root) -> bool:
    """Remove the HOLD file. For the CLI only; never import this from a gate."""
    try:
        hold_path(root).unlink()
        return True
    except FileNotFoundError:
        return False


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    root = os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent.parent
    cmd = argv[0] if argv else "status"
    if cmd == "on":
        print(f"HOLD set: {hold(root, ' '.join(argv[1:]) or 'manual hold')} (HARNESS_HOME={root})")
        return 0
    if cmd == "off":
        print("HOLD cleared" if release(root) else "no HOLD was set")
        return 0
    if cmd == "status":
        held = is_held(root)
        print(f"HELD ({describe(root)})" if held else "not held")
        return 0 if held else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())

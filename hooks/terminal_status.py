#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PostToolUse (optional terminal module): show agent state in the terminal tab.

Opt-in with HARNESS_TERMINAL_STATUS=1. Writes an iTerm2 badge (OSC 1337 SetBadgeFormat) to
/dev/tty: "working" after a tool call, "awaiting approval" when the response says a hook or
policy blocked the call. terminal_status_stop.py sets "idle" at Stop. Other terminals ignore the
sequence. Fail open.

---
type: code
kind: hook
purpose: PostToolUse hook (optional terminal module) that shows agent state in the terminal tab
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "terminal-status"


def set_badge(text: str) -> None:
    if os.environ.get("HARNESS_TERMINAL_STATUS") != "1":
        return
    seq = "\033]1337;SetBadgeFormat=" + base64.b64encode(text.encode()).decode() + "\007"
    try:
        with open("/dev/tty", "w") as tty:
            tty.write(seq)
    except OSError:
        pass


def run(e: ev.Event):
    resp = str(e.tool_response or "").lower()
    set_badge("awaiting approval" if "blocked" in resp[:500] else "working")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

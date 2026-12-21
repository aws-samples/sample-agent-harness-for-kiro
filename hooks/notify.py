#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Stop observer: desktop notification when a turn took longer than HARNESS_NOTIFY_AFTER_S (30).

Pairs with hooks/response_timer.py. macOS uses osascript, Linux uses notify-send when present;
other platforms do nothing. Always exits 0 (V3 reads a non-zero Stop exit as "continue").

---
type: code
kind: hook
purpose: Stop observer that sends a desktop notification when a turn took longer than a set number of seconds
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
from response_timer import timer_file  # noqa: E402

NAME = "notify"


def run(e: ev.Event):
    f = timer_file(e.session_id)
    if not f.exists():
        return None
    elapsed = time.time() - float(f.read_text(encoding="utf-8").strip() or 0)
    if elapsed < float(os.environ.get("HARNESS_NOTIFY_AFTER_S", "30")):
        return None
    msg = f"Agent turn finished after {int(elapsed)}s"
    if platform.system() == "Darwin" and shutil.which("osascript"):
        # msg travels as an argument of the script (item 1 of argv), never inside the AppleScript text.
        subprocess.run(["osascript", "-e", "on run argv", "-e",
                        'display notification (item 1 of argv) with title "Harness"', "-e", "end run", msg],
                       timeout=5, capture_output=True)
    elif shutil.which("notify-send"):
        subprocess.run(["notify-send", "Harness", msg], timeout=5, capture_output=True)
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

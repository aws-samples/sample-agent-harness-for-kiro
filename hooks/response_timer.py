#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""UserPromptSubmit observer: remember when this turn started (read by hooks/notify.py).

---
type: code
kind: hook
purpose: UserPromptSubmit observer that records when a turn started, read by hooks/notify.py
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "response-timer"


def timer_file(session: str) -> Path:
    d = ev.harness_home() / ".harness/timers"
    d.mkdir(parents=True, exist_ok=True)
    return d / (re.sub(r"[^A-Za-z0-9_-]", "_", session or "default") + ".start")


def run(e: ev.Event):
    timer_file(e.session_id).write_text(str(time.time()), encoding="utf-8")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

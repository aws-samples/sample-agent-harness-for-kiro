#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Stop (optional terminal module): set the terminal badge to "idle". See terminal_status.py.

---
type: code
kind: hook
purpose: Stop hook (optional terminal module) that sets the terminal badge to idle
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
from terminal_status import set_badge  # noqa: E402

NAME = "terminal-status-stop"


def run(e: ev.Event):
    set_badge("idle")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

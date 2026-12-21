#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""UserPromptSubmit (optional terminal module): set the terminal tab title from the prompt.

Opt-in with HARNESS_TERMINAL_TITLE=1. A pinned title in .harness/title (one line) wins over the
adaptive one. Writes the standard xterm OSC 0 sequence to /dev/tty, so it works in most
terminals; does nothing when there is no tty. Fail open.

---
type: code
kind: hook
purpose: UserPromptSubmit hook (optional terminal module) that sets the terminal tab title from the prompt
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "session-title"
STOP = {"the", "a", "an", "and", "or", "to", "of", "please", "can", "you", "i", "me", "my", "for"}


def derive(prompt: str, max_len: int = 40) -> str:
    words = [w for w in re.findall(r"[A-Za-z0-9][\w.-]*", prompt) if w.lower() not in STOP]
    return " ".join(words[:5])[:max_len]


def run(e: ev.Event):
    if os.environ.get("HARNESS_TERMINAL_TITLE") != "1":
        return None
    pinned = ev.harness_home() / ".harness/title"
    title = pinned.read_text(encoding="utf-8").strip() if pinned.exists() else derive(e.prompt)
    if not title:
        return None
    try:
        with open("/dev/tty", "w") as tty:
            tty.write(f"\033]0;{title}\007")
    except OSError:
        pass
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

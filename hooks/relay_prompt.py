#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""UserPromptSubmit and Stop observer: deliver advice that tool hooks queued (hooks/lib/relay.py).

At UserPromptSubmit the queued advice is printed to stdout, which the runtime adds to the
context. At Stop only urgent items (config/relay.json "urgent_hooks") are returned, as a JSON
block decision that asks the runtime for one more turn. Prints nothing when the queue is empty
or the relay is off (it is OFF unless HARNESS_RELAY=1). Always exits 0; fail open.

---
type: code
kind: hook
purpose: Drain the advisory relay queue into the next prompt, and urgent items at Stop
status: active
date: 2026-12-07
pii: none
tags: [scope/hooks]
---
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
import relay  # noqa: E402

NAME = "relay-prompt"


def run(e: ev.Event):
    if not relay.enabled():
        return None
    key = relay.session_key(e.session_id)
    if e.hook_event_name.lower() == "stop":
        return relay.drain_for_stop(key) or None
    relay.prune()
    return relay.drain_for_prompt(key) or None


if __name__ == "__main__":
    ev.run_observer(NAME, run, stdout=True)

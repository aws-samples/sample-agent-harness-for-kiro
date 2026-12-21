#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PostToolUse advisory (optional chat module): chat timestamps are UTC.

After a chat read tool (config/chat-tools.json "read_tools"), prints a reminder to stderr that the
returned timestamps are UTC and must be converted to HARNESS_TZ (an IANA zone such as
Europe/Berlin; default: the machine's zone) before saying "2 hours ago".
V3 caveat: kiro-cli 3.x drops exit-0 PostToolUse output from the model's context. Set
HARNESS_RELAY=1 to have hooks/lib/event.py queue this reminder and hooks/relay_prompt.py deliver
it at the next prompt (docs/HOOK-RELAY.md); otherwise put the rule in steering. Fail open.

---
type: code
kind: hook
purpose: PostToolUse advisory (optional chat module) noting that chat timestamps are UTC
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "tz-annotation"
DEFAULT_READ = ["get_messages", "get_thread", "search", "conversations_history", "get_channel_history"]


def local_zone() -> str:
    tz = os.environ.get("HARNESS_TZ")
    if tz:
        return tz
    off = dt.datetime.now().astimezone().strftime("%z")
    return f"UTC{off[:3]}:{off[3:]}"


def run(e: ev.Event):
    cfg = ev.load_json_config("config/chat-tools.json", {})
    if e.tool not in (cfg.get("read_tools") or DEFAULT_READ):
        return None
    return (f"[TZ] Chat timestamps are UTC. Convert to {local_zone()} before comparing them "
            "with calendar or email times, which are usually local.")


if __name__ == "__main__":
    ev.run_observer(NAME, run, ev.known_tool_names())

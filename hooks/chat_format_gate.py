#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PreToolUse gate: formatting rules for chat posts.

Blocks (exit 2) a chat post whose text contains '#' followed by a digit ("#2"). Many chat apps
auto-link that into a broken channel mention; write "item 2" instead. A real channel mention
("#team-room") starts with a letter and passes.

Optional house-style rules live in config/chat-format.json (empty by default):
  {"banned_substrings": [";"], "banned_regex": []}

Only tools in gate-tools.json "chat_post_tools" are checked.
Fail closed: any error in this gate blocks (see hooks/lib/event.py).

---
type: code
kind: gate
purpose: PreToolUse gate that enforces formatting rules on chat posts
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/gates]
---
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "chat-format-gate"
DEFAULT_TOOLS = ["post_message", "post_block_message", "schedule_message", "edit_message",
                 "update_message", "upload_file", "post_draft"]
HASH_DIGIT = re.compile(r"(?<![&\w])#\d")


def decide(e: ev.Event):
    cfg = ev.load_json_config("gate-tools.json", {})
    tools = set(cfg.get("chat_post_tools") or DEFAULT_TOOLS)
    if e.tool not in tools:
        return None
    text = e.text_fields()
    if not text:
        return None
    if HASH_DIGIT.search(text):
        raise ev.Blocked("chat text contains '#' followed by a digit (e.g. #2), which chat apps "
                         "auto-link into a broken channel mention. Write 'item 2' instead.")
    style = ev.load_json_config("config/chat-format.json", {})
    for sub in style.get("banned_substrings") or []:
        if sub and sub in text:
            raise ev.Blocked(f"chat text contains a banned substring {sub!r} "
                             "(config/chat-format.json).")
    for rx in style.get("banned_regex") or []:
        if re.search(rx, text):
            raise ev.Blocked(f"chat text matches banned pattern {rx!r} (config/chat-format.json).")
    return None


if __name__ == "__main__":
    ev.run_gate(NAME, decide, ev.known_tool_names(DEFAULT_TOOLS))

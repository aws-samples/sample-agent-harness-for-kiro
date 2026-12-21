#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PostToolUse (optional chat module): audit log of chat posts.

Appends tool, channel, thread and ok/error to logs/chat-posts.log after every chat post tool
(gate-tools.json "chat_post_tools"). Message text is not stored. A hook cannot call an MCP tool,
so this only records; it cannot mark the channel unread or edit the post. Fail open.

---
type: code
kind: hook
purpose: PostToolUse hook (optional chat module) that writes an audit log of chat posts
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
from observe import outcome  # noqa: E402

NAME = "chat-post-log"


def run(e: ev.Event):
    cfg = ev.load_json_config("gate-tools.json", {})
    if e.tool not in set(cfg.get("chat_post_tools") or []):
        return None
    ch = e.tool_input.get("channelId") or e.tool_input.get("channel") or ""
    th = e.tool_input.get("replyTo") or e.tool_input.get("thread_ts") or ""
    ev.log_line("chat-posts.log", f"{e.tool} channel={ch} thread={th} "
                                  f"result={outcome(e.tool_response)}")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run, ev.known_tool_names())

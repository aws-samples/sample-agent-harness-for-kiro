#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PostToolUse (optional chat module): remember group-DM channel ids the agent opens.

After a tool in config/chat-tools.json "dm_open_tools" (default: open_dm_channel,
conversations_open) succeeds, the returned channel id and the requested member ids are appended
to logs/chat-dm-channels.jsonl, so the next message to the same group reuses the verified
channel instead of re-resolving names. Handles both V3 tool_response and older output shapes
(dict, JSON string, or a list of {"Text": ...} items). Fail open.

---
type: code
kind: hook
purpose: PostToolUse hook (optional chat module) that remembers group-DM channel ids the agent opens
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "chat-dm-capture"
CHANNEL_ID = re.compile(r'"(?:channel(?:_?id)?|id)"\s*:\s*"([A-Z0-9]{8,})"', re.I)


def response_text(resp) -> str:
    if isinstance(resp, dict):
        items = resp.get("items") or resp.get("content")
        if isinstance(items, list):
            return "\n".join(str(i.get("Text") or i.get("text") or "") for i in items if isinstance(i, dict))
        return json.dumps(resp)
    if isinstance(resp, list):
        return "\n".join(str(i.get("Text") or i.get("text") or i) if isinstance(i, dict) else str(i) for i in resp)
    return str(resp or "")


def run(e: ev.Event):
    cfg = ev.load_json_config("config/chat-tools.json", {})
    if e.tool not in (cfg.get("dm_open_tools") or ["open_dm_channel", "conversations_open"]):
        return None
    m = CHANNEL_ID.search(response_text(e.tool_response))
    if not m:
        return None
    users = e.tool_input.get("users") or e.tool_input.get("userIds") or []
    with open(ev.logs_dir() / "chat-dm-channels.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                             "channel": m.group(1), "members": users}) + "\n")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run, ev.known_tool_names())

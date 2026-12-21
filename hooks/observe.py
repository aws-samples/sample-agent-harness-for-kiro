#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PostToolUse observer: the entry point of the learning loop.

Appends one line per tool call to the observations file (learning/config.json
paths.observations, default logs/observations.jsonl), in the format learning/instincts.py reads:
  {ts, timestamp, session, tool, server, input_keys, input (<=200 chars), input_summary, outcome}
Credential-shaped strings and email addresses are redacted (hooks/lib/scan.py redact) BEFORE
the summary is cut to length.
outcome is "error" when the tool_response looks like a failure, else "ok". Full tool output is
never stored. The statistical learner (instincts) and the retro reviewer read this file.

Writes nothing unless the learning loop is switched on (learning/config.json enabled, or
HARNESS_LEARNING_ENABLED=1), so enabling this hook alone does not start logging.
logs/ is gitignored by the kit. Fail open: errors are logged, nothing blocks.

---
type: code
kind: hook
purpose: PostToolUse observer, the entry point of the learning loop
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
import scan  # noqa: E402

NAME = "observe"
ERROR_MARKERS = ("error", "exception", "traceback", "denied", "not found", "timed out", "failed")


def outcome(resp) -> str:
    if isinstance(resp, dict):
        if resp.get("isError") or resp.get("is_error") or resp.get("error"):
            return "error"
        resp = json.dumps(resp)[:2000]
    text = str(resp or "")[:2000].lower()
    return "error" if any(m in text[:300] for m in ERROR_MARKERS) else "ok"


def run(e: ev.Event):
    if ev.hook_profile() == "minimal" or not ev.learning_enabled():
        return None
    summary = scan.redact(json.dumps(e.tool_input, default=str))[:200]
    ts = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    row = {
        "ts": ts,
        "timestamp": ts,
        "session": e.session_id,
        "event": e.hook_event_name or "PostToolUse",
        "tool": e.tool,
        "server": e.server,
        "input_keys": sorted(e.tool_input.keys())[:20],
        "input": summary,
        "input_summary": summary,
        "outcome": outcome(e.tool_response),
    }
    obs = ev.learning_path("observations")
    obs.parent.mkdir(parents=True, exist_ok=True)
    with open(obs, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run, ev.known_tool_names())

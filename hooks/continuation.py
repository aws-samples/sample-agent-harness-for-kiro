#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""UserPromptSubmit: after a context compaction, remind the agent that a backlog run is live.

If tmp/backlog-run.json exists, prints (to stdout, which UserPromptSubmit injects into context)
the current task and start time, and tells the agent to resume from its TODO list.
Fail open.

---
type: code
kind: hook
purpose: UserPromptSubmit hook that reminds the agent after a context compaction that a backlog run is live
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "continuation"


def run(e: ev.Event):
    state = Path(e.cwd) / "tmp/backlog-run.json"
    if not state.exists():
        return None
    d = json.loads(state.read_text(encoding="utf-8"))
    return ("[CONTINUATION] A backlog run is in progress since "
            f"{d.get('started', 'unknown')}. Current task: {d.get('current_task', 'unknown')}. "
            "Check your TODO list and resume where you left off. "
            "When the run is complete, delete tmp/backlog-run.json.")


if __name__ == "__main__":
    ev.run_observer(NAME, run, stdout=True)

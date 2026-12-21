#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""UserPromptSubmit observer: keep the user's prompts for the learning loop.

Writes the prompt to logs/prompts.jsonl and a 200-character observation (tool "user_prompt",
the format learning/instincts.py reads) to the observations file. Credential-shaped strings and
email addresses are redacted first (hooks/lib/scan.py redact). Both stay on this machine (logs/ is gitignored). Prompts can contain
anything the user typed, so treat logs/ as private. Disable with HARNESS_PC_DISABLE=1.
Corrections ("no, I said draft") in this log are what the learner turns into rules.
Fail open.

---
type: code
kind: hook
purpose: UserPromptSubmit observer that keeps the user's prompts for the learning loop
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
import scan  # noqa: E402

NAME = "prompt-capture"


def run(e: ev.Event):
    if os.environ.get("HARNESS_PC_DISABLE") == "1" or not e.prompt or not ev.learning_enabled():
        return None
    ts = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    prompt = scan.redact(e.prompt)
    with open(ev.logs_dir() / "prompts.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": ts, "session": e.session_id, "prompt": prompt}) + "\n")
    obs = ev.learning_path("observations")
    obs.parent.mkdir(parents=True, exist_ok=True)
    with open(obs, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": ts, "timestamp": ts, "session": e.session_id,
                             "event": "UserPromptSubmit", "tool": "user_prompt",
                             "input": prompt[:200], "input_summary": prompt[:200],
                             "outcome": "ok"}) + "\n")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

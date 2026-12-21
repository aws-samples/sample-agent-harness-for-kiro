#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PreToolUse action: create a safety branch before the first write of a backlog run.

Active only while tmp/backlog-run.json exists (a backlog-execution workflow writes it at start and
deletes it at the end). On the first WRITE-capable tool call of that run, if the repo is on its
default branch, it runs `git checkout -b harness/bb-<date>-<task>` once (marker tmp/bb-branched).
Reads never trigger it: switching branches changes the working tree for every session sharing it.

Not a gate (never blocks). Fail open: errors are logged.

---
type: code
kind: hook
purpose: PreToolUse action that creates a safety branch before the first write of a backlog run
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
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "auto-branch"
WRITE_TOOLS = {"fs_write", "fs_append", "str_replace", "delete_file", "write", "execute_bash",
               "shell", "execute_cmd"}
DEFAULT_BRANCHES = {"main", "master", "trunk"}


def run(e: ev.Event):
    root = Path(e.cwd)
    state = root / "tmp/backlog-run.json"
    marker = root / "tmp/bb-branched"
    if not state.exists() or marker.exists() or e.tool not in WRITE_TOOLS:
        return None
    cur = subprocess.run(["git", "-C", str(root), "branch", "--show-current"],
                         capture_output=True, text=True, timeout=10).stdout.strip()
    if cur not in DEFAULT_BRANCHES:
        return None
    task = str(json.loads(state.read_text(encoding="utf-8")).get("current_task", "bb"))
    task = re.sub(r"[^A-Za-z0-9._-]", "-", task)[:40] or "bb"
    branch = f"harness/bb-{dt.date.today():%Y%m%d}-{task}"
    r = subprocess.run(["git", "-C", str(root), "checkout", "-b", branch],
                       capture_output=True, text=True, timeout=20)
    if r.returncode == 0:
        marker.touch()
        return f"[AUTO-BRANCH] created {branch} for this backlog run"
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

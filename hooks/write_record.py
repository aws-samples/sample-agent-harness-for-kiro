#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PostToolUse on file-edit tools: record each TRACKED file this session wrote, warn at N dirty.

Appends {"ts", "path"} to <logs>/session-writes/<session>.jsonl (utils/dirty_gate.py reads it:
`dirty_gate.py end` blocks while a recorded file is neither committed nor parked). Only file-edit
tools are recorded; untracked, ignored and outside-the-repo paths are skipped. When the session has
HARNESS_DIRTY_GUARD_N (default 5, an example value) recorded files still uncommitted, it prints one
advisory per HARNESS_DIRTY_WARN_EVERY_S seconds (default 600). HARNESS_DIRTY_GUARD=off silences it.

Opt-in: the manifest ships disabled. Fail open: this is a recorder, never a gate.

---
type: code
kind: hook
purpose: Record tracked files a session wrote so the end-of-session dirty gate can tell which are its own
status: active
pii: none
tags: [scope/hooks, topic/git]
---
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import event as ev  # noqa: E402
from utils import dirty_gate as dg  # noqa: E402

NAME = "write-record"
WRITE_TOOLS = {"fs_write", "write", "str_replace", "fs_append", "write_file"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def run(e: ev.Event):
    if e.tool not in WRITE_TOOLS or not e.session_id:
        return None
    target = str(e.tool_input.get("path") or e.tool_input.get("file_path") or "")
    if not target:
        return None
    r = subprocess.run(["git", "-C", e.cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode:
        return None
    root = Path(r.stdout.strip())
    try:
        rel = dg.normalize(root, [target], base=Path(e.cwd))[0]
    except RuntimeError:
        return None
    if not dg.git(root, "ls-files", "--", rel).strip():
        return None  # untracked, ignored or outside the repo
    f = dg.writes_file(root, e.session_id)
    with ev.open_private_append(f) as fh:
        fh.write(json.dumps({"ts": int(time.time()), "path": rel}) + "\n")
    if os.environ.get("HARNESS_DIRTY_GUARD", "").lower() == "off":
        return None
    n = _int("HARNESS_DIRTY_GUARD_N", 5)
    mine = dg.recorded(root, e.session_id) & set(dg.dirty_tracked(root))
    stamp = f.with_name("." + f.stem + ".warned")
    every = _int("HARNESS_DIRTY_WARN_EVERY_S", 600)
    if len(mine) >= n and (not stamp.exists() or time.time() - stamp.stat().st_mtime > every):
        stamp.write_text("1")
        return (f"git hygiene (advisory): this session has {len(mine)} tracked files edited and uncommitted. "
                "Checkpoint the finished ones: python3 utils/commit_paths.py -m MSG <paths> "
                "(or park them). Silence: HARNESS_DIRTY_GUARD=off.")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run, ev.known_tool_names())

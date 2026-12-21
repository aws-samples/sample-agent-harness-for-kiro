#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Stop: write tmp/session-recovery.json so the next session can resume quickly.

Records: time, session id, branch, dirty-file count + first 20 paths, the last 5 commits, and an
active backlog run (tmp/backlog-run.json) if any. Always exits 0. Fail open.

---
type: code
kind: hook
purpose: Stop hook that writes tmp/session-recovery.json so the next session can resume quickly
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "session-persist"


def git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=10)
    return r.stdout if r.returncode == 0 else ""


def run(e: ev.Event):
    root = Path(e.cwd)
    dirty = [ln[3:] for ln in git(root, "status", "--porcelain").splitlines() if ln]
    run_state = root / "tmp/backlog-run.json"
    data = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "session_id": e.session_id,
        "branch": git(root, "branch", "--show-current").strip(),
        "dirty_count": len(dirty),
        "dirty_files": dirty[:20],
        "recent_commits": git(root, "log", "--oneline", "-5").splitlines(),
        "backlog_run": json.loads(run_state.read_text(encoding="utf-8")) if run_state.exists() else None,
    }
    out = root / "tmp/session-recovery.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(out)
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

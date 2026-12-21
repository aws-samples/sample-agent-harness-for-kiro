#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PostToolUse: learn from how the human edited a machine draft before it was published.

When a send/post tool succeeds and a first-draft snapshot exists in
$HARNESS_DRAFT_SNAPSHOT_DIR (default reports/weekly/.drafts/, newest *.md), the snapshot is
diffed against the text that was actually sent. A non-trivial diff is written as a learning
candidate to .kiro/retro/pending/draft-diff-<epoch>.json for the retro review. The snapshot is
then renamed *.captured so it is used once. Your drafting workflow writes the snapshot.
Fail open.

---
type: code
kind: hook
purpose: PostToolUse hook that learns from how a human edited a machine draft before it was published
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import difflib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "draft-diff-capture"
MIN_CHANGED_LINES = 2


def run(e: ev.Event):
    cfg = ev.load_json_config("gate-tools.json", {})
    if e.tool not in set(cfg.get("send_tools") or []):
        return None
    sent = e.text_fields()
    if not sent:
        return None
    snap_dir = Path(os.environ.get("HARNESS_DRAFT_SNAPSHOT_DIR",
                                   str(Path(e.cwd) / "reports/weekly/.drafts")))
    snaps = sorted(snap_dir.glob("*.md"), key=lambda p: p.stat().st_mtime) if snap_dir.is_dir() else []
    if not snaps:
        return None
    first = snaps[-1].read_text(encoding="utf-8")
    diff = list(difflib.unified_diff(first.splitlines(), sent.splitlines(), "machine-draft",
                                     "published", lineterm=""))
    changed = [d for d in diff if d[:1] in "+-" and not d.startswith(("+++", "---"))]
    if len(changed) >= MIN_CHANGED_LINES:
        pending = Path(e.cwd) / ".kiro/retro/pending"
        pending.mkdir(parents=True, exist_ok=True)
        out = pending / f"draft-diff-{int(time.time())}.json"
        out.write_text(json.dumps({"source": "draft-diff", "tool": e.tool,
                                   "snapshot": snaps[-1].name, "diff": diff[:400]}, indent=2),
                       encoding="utf-8")
    snaps[-1].rename(snaps[-1].with_suffix(".captured"))
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run, ev.known_tool_names())

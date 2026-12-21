#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PostToolUse on file writes: stamp `session_id` and `host` into a markdown note's frontmatter.

Only touches .md files inside the workspace that ALREADY have YAML frontmatter, and only when
HARNESS_SESSION_STAMP=1. Gives every brain note a pointer back to the session that wrote it.
Host label: HARNESS_HOST_LABEL (default "local"). Fail open.

---
type: code
kind: hook
purpose: PostToolUse hook that stamps session_id and host into a markdown note's frontmatter on file writes
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "session-stamp"
WRITE_TOOLS = {"fs_write", "write", "str_replace", "fs_append", "write_file"}
FM = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)


def stamp(text: str, sid: str, host: str) -> str:
    m = FM.match(text)
    if not m:
        return text
    body = m.group(1)
    for key, val in (("session_id", sid), ("host", host)):
        if re.search(rf"^{key}:", body, re.M):
            body = re.sub(rf"^{key}:.*$", f"{key}: {val}", body, flags=re.M)
        else:
            body += f"\n{key}: {val}"
    return f"---\n{body}\n---\n" + text[m.end():]


def run(e: ev.Event):
    if os.environ.get("HARNESS_SESSION_STAMP") != "1" or e.tool not in WRITE_TOOLS:
        return None
    target = str(e.tool_input.get("path") or e.tool_input.get("file_path") or "")
    if not target.endswith(".md") or not e.session_id:
        return None
    cwd = Path(e.cwd).resolve()
    p = (cwd / target).resolve()
    if cwd not in p.parents or not p.exists():
        return None
    text = p.read_text(encoding="utf-8")
    new = stamp(text, e.session_id, os.environ.get("HARNESS_HOST_LABEL", "local"))
    if new != text:
        p.write_text(new, encoding="utf-8")
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

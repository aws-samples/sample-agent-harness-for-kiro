#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""SessionStart: credential status + brain freshness, injected into the new session's context.

  * Credentials: if HARNESS_CRED_CHECK is set (for example "aws sts get-caller-identity") AND its program is
    listed in config/operator-programs.txt (ships empty; one absolute path or program name per line), it is
    run with a 10 s timeout and reported as active/expired. An unlisted program is not run and the line says so. Nothing is refreshed automatically;
    set HARNESS_CRED_REFRESH_HINT to the command you want the agent to suggest.
  * Freshness: reads `last_synced:` from brain/knowledgebases/source-health.md and warns when older
    than HARNESS_BRAIN_STALE_H hours (default 4).
Never blocks. stdout is injected at SessionStart. Fail open.

---
type: code
kind: hook
purpose: SessionStart hook that injects credential status and brain freshness into the new session
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import datetime as dt
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
import launch  # noqa: E402

NAME = "session-start"


def cred_line() -> str:
    cmd = os.environ.get("HARNESS_CRED_CHECK", "").strip()
    if not cmd:
        return ""
    # HARNESS_CRED_CHECK is operator-supplied, so it is not trusted to name a program by itself: it is split into
    # an argv list (no shell) and its program must be listed in config/operator-programs.txt (ships empty, so the
    # check is off until the operator lists the program). hooks/lib/launch.py refuses anything else (fail closed).
    try:
        argv = shlex.split(cmd)
        ok = launch.run(argv, names=(), home=ev.harness_home(), capture_output=True, timeout=10).returncode == 0
    except PermissionError:
        return ("credentials: check NOT RUN (the program in HARNESS_CRED_CHECK is not listed in "
                "config/operator-programs.txt)")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        ok = False
    if ok:
        return "credentials: active"
    hint = os.environ.get("HARNESS_CRED_REFRESH_HINT", "refresh your credentials")
    return f"credentials: EXPIRED or unavailable ({hint})"


def freshness_line() -> str:
    health = ev.harness_home() / "brain/knowledgebases/source-health.md"
    if not health.exists():
        return "brain: no brain/knowledgebases/source-health.md yet (run your sync workflow)"
    m = re.search(r"^last_synced:\s*(\S+)", health.read_text(encoding="utf-8"), re.M)
    if not m:
        return ""
    ts = dt.datetime.fromisoformat(m.group(1).replace("Z", "+00:00"))
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=dt.timezone.utc)
    hours = (dt.datetime.now(dt.timezone.utc) - ts).total_seconds() / 3600
    limit = float(os.environ.get("HARNESS_BRAIN_STALE_H", "4"))
    return f"brain: last synced {hours:.1f}h ago (stale, re-sync before relying on it)" if hours > limit else ""


def run(e: ev.Event):
    if ev.hook_profile() == "minimal":
        return None
    lines = [x for x in (cred_line(), freshness_line()) if x]
    return "\n".join(lines) if lines else None


if __name__ == "__main__":
    ev.run_observer(NAME, run, stdout=True)

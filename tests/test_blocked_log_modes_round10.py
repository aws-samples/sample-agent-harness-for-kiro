# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Round 10 regression test: the blocked-send log and a new logs/ directory are owner-only.

The log holds recipients and subjects of blocked sends (review 3, NOTE 4).

---
type: test
kind: unit
purpose: Regression test that the blocked-send log is created 0600 inside a 0700 logs directory
status: active
date: 2026-12-21
pii: none
tags: [scope/tests, topic/unit]
---
"""
from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hooks" / "lib"))
import approval  # noqa: E402


def mode(p: Path) -> int:
    return stat.S_IMODE(p.stat().st_mode)


@pytest.mark.skipif(os.name == "nt", reason="POSIX modes")
def test_blocked_log_and_new_logs_dir_are_owner_only(tmp_path, monkeypatch):
    logs = tmp_path / "state" / "logs"
    monkeypatch.setenv("HARNESS_LOG_DIR", str(logs))
    old = os.umask(0o022)
    try:
        approval.record_blocked("send_email", {"to": "a@example.com", "subject": "s", "body": "b"})
    finally:
        os.umask(old)
    log = logs / approval.BLOCKED_LOG
    assert json.loads(log.read_text().splitlines()[0])["tool"] == "send_email"
    assert mode(log) == 0o600
    assert mode(logs) == 0o700

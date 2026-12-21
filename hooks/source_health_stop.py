#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Stop: warn (stderr) when brain/knowledgebases/source-health.md lists STALE or FAILED sources.

Always exits 0: V3 reads a non-zero Stop exit as "continue the turn".

---
type: code
kind: hook
purpose: Stop hook that warns on stderr when the source-health note lists STALE or FAILED sources
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "source-health-stop"


def run(e: ev.Event):
    health = ev.harness_home() / "brain/knowledgebases/source-health.md"
    if not health.exists():
        return None
    n = sum(1 for ln in health.read_text(encoding="utf-8").splitlines()
            if re.search(r"\b(STALE|FAILED)\b", ln))
    return f"source health: {n} stale/failed source(s); refresh before the next briefing" if n else None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

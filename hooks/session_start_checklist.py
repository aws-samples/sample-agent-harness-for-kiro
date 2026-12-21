#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""UserPromptSubmit: on a start-of-session prompt, inject the list of stale data sources.

Trigger phrases come from config/session-start.json {"triggers": [...]} (defaults below).
Reads brain/knowledgebases/source-health.md and lists lines marked STALE or FAILED, so the briefing
says which inputs are old before it presents anything as current. stdout is injected.
Fail open.

---
type: code
kind: hook
purpose: UserPromptSubmit hook that lists stale data sources on a start-of-session prompt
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

NAME = "session-start-checklist"
DEFAULT_TRIGGERS = ["sos", "good morning", "start session", "where were we"]


def run(e: ev.Event):
    cfg = ev.load_json_config("config/session-start.json", {})
    triggers = [t.lower() for t in cfg.get("triggers") or DEFAULT_TRIGGERS]
    p = e.prompt.strip().lower()
    if not any(p.startswith(t) for t in triggers):
        return None
    health = ev.harness_home() / "brain/knowledgebases/source-health.md"
    if not health.exists():
        return None
    stale = [ln.strip("-| ").strip() for ln in health.read_text(encoding="utf-8").splitlines()
             if re.search(r"\b(STALE|FAILED)\b", ln)]
    if not stale:
        return None
    return (f"SESSION-START CHECK: {len(stale)} source(s) are stale or failed: "
            + "; ".join(s[:80] for s in stale[:10])
            + ". Refresh them or label their data as stale before presenting it.")


if __name__ == "__main__":
    ev.run_observer(NAME, run, stdout=True)

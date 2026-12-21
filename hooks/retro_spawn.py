#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""SessionStart: inject the top learned rules and a one-line retro nudge.

  * Ranks the "### <trigger>" entries of the learned-rules file (learning/config.json
    paths.learned, default learning/learned/global.md, the file promote.py writes) by severity
    (critical > high > medium > low), then confidence, then file order, and injects the top
    HARNESS_INSTINCT_TOP_K (default 25) as "trigger: Do ..." lines. On kiro-cli 3.x this is the
    reliable place for learned rules to reach the model (PreToolUse output is dropped).
  * Counts pending candidates (paths.pending_dir, default learning/state/pending/*.json, where
    the analyzers write) and, when there are any, adds one line asking for a review. It never
    promotes anything itself.
stdout is injected at SessionStart. Fail open.

---
type: code
kind: hook
purpose: SessionStart hook that injects the top learned rules and a one-line retro nudge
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

NAME = "retro-spawn"
SEVERITY = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def parse_rules(text: str):
    rules = []
    for i, block in enumerate(re.split(r"^### ", text, flags=re.M)[1:]):
        lines = block.splitlines()
        trigger = lines[0].strip()
        do = next((ln.split("**Do**", 1)[1].strip(" :") for ln in lines if "**Do**" in ln), "")
        sev = re.search(r"Severity\**:?\s*(\w+)", block, re.I)
        conf = re.search(r"Confidence\**:?\s*([0-9.]+)", block, re.I)
        if do:
            rules.append((SEVERITY.get((sev.group(1) if sev else "medium").lower(), 2),
                          -float(conf.group(1)) if conf else -0.5, i, trigger, do))
    return sorted(rules)


def run(e: ev.Event):
    if ev.hook_profile() == "minimal":
        return None
    out = []
    learned = ev.learning_path("learned")
    if learned.exists():
        k = int(os.environ.get("HARNESS_INSTINCT_TOP_K", "25"))
        top = parse_rules(learned.read_text(encoding="utf-8"))[:k]
        if top:
            out.append(f"[LEARNED RULES: top {len(top)}]")
            out.extend(f"- {t}: {d}" for _, _, _, t, d in top)
    pending = ev.learning_path("pending_dir")
    n = len(list(pending.glob("*.json"))) if pending.is_dir() else 0
    if n:
        out.append(f"[RETRO] {n} learning candidate file(s) wait for review: "
                   "python3 -m learning.loop promote (lists ids), then --apply --approve <id>.")
    return "\n".join(out) if out else None


if __name__ == "__main__":
    ev.run_observer(NAME, run, stdout=True)

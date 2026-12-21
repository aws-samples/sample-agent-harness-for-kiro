#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PreToolUse advisory: surface learned rules at the moment they apply.

Maps the tool to a category (config/instinct-categories.json), then prints the "### trigger" and
"- **Do**" lines of that "## Category" section of the learned-rules file to stderr, plus any
"## Auto-Learned" rule whose trigger names the tool, and records a fire in
logs/instinct-registry.json (used to find rules that never fire).
The file is learning/config.json paths.learned (default learning/learned/global.md): the same
file learning/promote.py writes, so an approved rule is the rule this hook surfaces.

Never blocks. V3 caveat: kiro-cli 3.x drops exit-0 output of PreToolUse hooks from the model's
context, so by default this hook is a fire counter, not a reminder. With HARNESS_RELAY=1 the
advice is queued by hooks/lib/event.py and delivered at the next prompt by hooks/relay_prompt.py
(see docs/HOOK-RELAY.md for the version it was checked on). Without the relay, put the same rules
in steering or inject them at SessionStart (hooks/retro_spawn.py does).
Fail open: errors are logged, the tool call proceeds.

---
type: code
kind: hook
purpose: PreToolUse advisory that surfaces learned rules at the moment they apply
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "instinct-check"
DEFAULT_MAP = {
    "Scheduling": ["create_calendar_event", "calendar_meeting", "find_meeting_times"],
    "Communication": ["send_email", "email_send", "email_reply", "email_draft", "post_message",
                      "post_draft", "schedule_message", "upload_file"],
    "Research": ["web_search", "web_fetch"],
    "Shell": ["execute_bash", "shell"],
}


def category_for(tool: str) -> str:
    mapping = ev.load_json_config("config/instinct-categories.json", DEFAULT_MAP)
    for cat, tools in mapping.items():
        if tool in tools:
            return cat
    return ""


AUTO = "Auto-Learned"


def _section(text: str, name: str) -> str:
    m = re.search(rf"^## {re.escape(name)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def rules_for(category: str, learned: Path, limit: int = 12, tool: str = "") -> str:
    text = learned.read_text(encoding="utf-8")
    lines = [ln for ln in _section(text, category).splitlines()
             if ln.startswith("### ") or ln.startswith("- **Do**")] if category else []
    if tool:  # promoted rules live in one section; keep those that name this tool
        for block in re.split(r"^### ", _section(text, AUTO), flags=re.M)[1:]:
            head = block.splitlines()[0]
            if re.search(rf"\b{re.escape(tool)}\b", head):
                do = next((ln for ln in block.splitlines() if ln.startswith("- **Do**")), "")
                lines += [f"### {head}"] + ([do] if do else [])
    return "\n".join(lines[:limit])


def record_fire(category: str) -> None:
    reg = ev.logs_dir() / "instinct-registry.json"
    data = json.loads(reg.read_text(encoding="utf-8")) if reg.exists() else {}
    data[category] = int(data.get(category, 0)) + 1
    tmp = reg.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(reg)


def run(e: ev.Event):
    if ev.hook_profile() == "minimal":
        return None
    cat = category_for(e.tool)
    learned = ev.learning_path("learned")
    if not e.tool or not learned.exists():
        return None
    rules = rules_for(cat, learned, tool=e.tool)
    if not rules:
        return None
    record_fire(cat or AUTO)
    return f"[INSTINCT REMINDER for {e.tool} -> {cat or AUTO}]\n{rules}"


if __name__ == "__main__":
    ev.run_observer(NAME, run, ev.known_tool_names())

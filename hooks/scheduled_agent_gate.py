#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PreToolUse gate for an UNATTENDED scheduled agent (cron, CI, a chat bot lane).

Active only when HARNESS_SCHEDULED_AGENT=<agent-name> is set by whatever launches the run.
Interactive sessions are not affected. V3 hooks apply to every agent in a workspace, so the
launcher's env var is how this gate knows which agent it is guarding.

Per-agent rules come from config/scheduled-agent.json:
  {
    "agents": {
      "<agent-name>": {
        "chat_tools": ["post_message"],          # the only chat write tools it may call
        "chat_channels": [],                     # allowlist; EMPTY = no posts at all
        "required_tag": "",                      # text every post must contain, e.g. "[bot]"
        "posts_per_thread": 5, "thread_window_s": 21600, "posts_per_hour": 8,
        "write_roots": ["tmp/scheduled-agent/"], # fs writes only under these (relative to cwd)
        "denied_shell_patterns": ["git push --force", "git push -f", "merge", "approve"]
      }
    }
  }
Decisions:
  * STOP file  tmp/<agent>/STOP exists              -> every non-read tool is denied
  * switch "scheduled-agent" or "<agent>" off (hooks/lib/switch.py, may expire) -> same
  * agent entry with "group": "factory" while switch "factory" is off (utils/controls.py) -> same
  * chat write not in chat_tools, or channel not in the allowlist, or tag missing -> deny
  * rate caps: per thread (replyTo) per window, and per hour overall. The post ledger lives in
    logs/ (a path the agent is not allowed to write), so the agent cannot reset its own caps.
  * fs write outside write_roots, or a shell command matching denied_shell_patterns -> deny
  * a web tool (web_fetch, web_search, ...) not listed in web_tools -> deny (a URL can carry data out)
  * an agent name with no config entry -> deny everything except reads (fail closed)

Fail closed: any error in this gate blocks (see hooks/lib/event.py).

---
type: code
kind: gate
purpose: PreToolUse gate for an unattended scheduled agent (cron, CI, a chat bot lane)
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/gates]
---
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
import switch  # noqa: E402

NAME = "scheduled-agent-gate"
WRITE_TOOLS = {"fs_write", "write", "str_replace", "fs_append", "delete_file", "write_file"}
SHELL_TOOLS = {"execute_bash", "shell", "execute_cmd", "run_command"}
READ_PREFIXES = ("read", "get_", "list_", "search", "grep", "glob", "file_search",
                 "load_resource", "code", "fs_read")
# Web tools reach the open internet: a URL or query can carry data out. In a headless run they
# are allowed only when the agent's entry lists them in "web_tools".
WEB_TOOLS = {"web_fetch", "web_search", "remote_web_search", "fetch", "http_request"}


def is_read(tool: str) -> bool:
    return (tool.startswith(READ_PREFIXES) or tool in {"read_file", "list_directory"}) \
        and tool not in WEB_TOOLS


def ledger_path(agent: str) -> Path:
    return ev.logs_dir() / f"scheduled-agent-posts-{agent}.jsonl"


def recent_posts(agent: str, since: float):
    p = ledger_path(agent)
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if float(row.get("ts", 0)) >= since:
            rows.append(row)
    return rows


def decide(e: ev.Event):
    agent = os.environ.get("HARNESS_SCHEDULED_AGENT", "").strip()
    if not agent:
        return None
    tool = e.tool
    if not tool or is_read(tool):
        return None
    # Expiring switches (hooks/lib/switch.py): "scheduled-agent" pauses every scheduled agent,
    # a switch named after the agent pauses just that one. Unreadable switch files count as off.
    for sw in ("scheduled-agent", agent):
        if switch.is_off(sw, root=ev.harness_home()):
            raise ev.Blocked(f"switch '{sw}' is off (hooks/lib/switch.py status); non-read tools "
                             "are denied until it expires or a person runs 'switch.py on'.")
    cfg = ev.load_json_config("config/scheduled-agent.json", {"agents": {}})
    rules = (cfg.get("agents") or {}).get(agent)
    if rules is None:
        raise ev.Blocked(f"scheduled agent '{agent}' has no entry in config/scheduled-agent.json; "
                         "only reads are allowed.")
    # Named control (utils/controls.py): an agent that declares "group": "factory" is off while the
    # "factory" switch is off. An agent with no group is not affected.
    if rules.get("group") == "factory" and switch.is_off("factory", root=ev.harness_home()):
        raise ev.Blocked("switch 'factory' is off (utils/controls.py status); non-read tools are denied "
                         "for factory agents until it expires or a person runs 'controls.py factory on'.")
    if tool in WEB_TOOLS:
        if tool not in (rules.get("web_tools") or []):
            raise ev.Blocked(f"'{tool}' can send data to the internet; add it to this agent's "
                             "web_tools in config/scheduled-agent.json to allow it.")
        return None
    stop = Path(e.cwd) / "tmp" / agent / "STOP"
    if stop.exists():
        raise ev.Blocked(f"STOP file present ({stop}); all non-read tools are denied.")

    gate_cfg = ev.load_json_config("gate-tools.json", {})
    chat_writes = set(gate_cfg.get("chat_post_tools") or []) | set(gate_cfg.get("send_tools") or [])
    if tool in chat_writes or tool.startswith(("post_", "send_", "upload_", "schedule_")):
        if tool not in (rules.get("chat_tools") or []):
            raise ev.Blocked(f"'{tool}' is not in this agent's chat_tools.")
        channel = str(e.tool_input.get("channelId") or e.tool_input.get("channel") or "")
        if channel not in (rules.get("chat_channels") or []):
            raise ev.Blocked(f"channel '{channel}' is not in this agent's allowlist.")
        text = e.text_fields()
        tag = rules.get("required_tag") or ""
        if tag and tag not in text:
            raise ev.Blocked(f"post is missing the required tag {tag!r}.")
        now = time.time()
        hour = recent_posts(agent, now - 3600)
        if len(hour) >= int(rules.get("posts_per_hour", 8)):
            raise ev.Blocked("hourly post cap reached; wait or reply in an existing thread later.")
        thread = str(e.tool_input.get("replyTo") or e.tool_input.get("thread_ts") or "")
        if thread:
            window = recent_posts(agent, now - float(rules.get("thread_window_s", 21600)))
            if sum(1 for r in window if r.get("thread") == thread) >= int(rules.get("posts_per_thread", 5)):
                raise ev.Blocked(f"per-thread cap reached for thread {thread}.")
        # Reserve the post BEFORE the call, so a crash after posting still counts it.
        with open(ledger_path(agent), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": now, "tool": tool, "channel": channel, "thread": thread}) + "\n")
        return None

    if tool in WRITE_TOOLS:
        target = str(e.tool_input.get("path") or e.tool_input.get("file_path")
                     or e.tool_input.get("targetFile") or "")
        cwd = Path(e.cwd).resolve()
        resolved = (cwd / target).resolve() if target else cwd
        roots = [(cwd / r).resolve() for r in (rules.get("write_roots") or [])]
        if not any(resolved == r or r in resolved.parents for r in roots):
            raise ev.Blocked(f"write to '{target}' is outside this agent's write_roots.")
        return None

    if tool in SHELL_TOOLS:
        cmd = str(e.tool_input.get("command") or "")
        for pat in rules.get("denied_shell_patterns") or []:
            if pat and pat in cmd:
                raise ev.Blocked(f"shell command matches denied pattern {pat!r}.")
        return None
    return None


if __name__ == "__main__":
    ev.run_gate(NAME, decide, ev.known_tool_names())

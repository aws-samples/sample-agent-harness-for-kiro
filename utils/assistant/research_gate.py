#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Pre-tool gate for a headless research run: read-only tools only, on a call budget.

Active only when the launcher sets ASSISTANT_RESEARCH_RUN=<run id> (answer_pipeline.py does). Other
variables it reads: ASSISTANT_TOOL_ALLOW (comma list of allowed tool names), ASSISTANT_RESEARCH_COUNTER
and ASSISTANT_RESEARCH_LIMIT (the call budget, research_contract.guard_call), ASSISTANT_BREAKER_DIR
(an open source in source_breaker.py denies its tools).
A call is denied when: the tool is not on the allowlist; its name is write-class or send-class (post,
send, create, approve, ...); it is a shell tool whose command is not a plain read (redirects, pipes,
chaining, substitution, or a command outside a short read list are all refused); its source breaker is
open; or the call budget is spent. Every denial is logged to logs/research-denials.jsonl (run, tool,
reason; never the arguments). The agent being refused cannot change this: the gate runs in the hook
process, not in the agent.
Library: decide_tool(tool, tool_input, env=None) -> (allowed, reason). Hook entry: stdin event JSON,
exit 2 on deny (hooks/lib/event.run_gate).
Called by: the researcher's hook configuration (set up by the operator), tests/test_answer_pipeline.py.
Stdlib only.

---
type: code
kind: hook
purpose: Deny every non-read, send-class or over-budget tool call inside a headless research run
status: draft
pii: none
tags: [scope/assistant, scope/safety]
called_by: [utils/assistant/answer_pipeline.py]
---
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant_common as ac  # noqa: E402
import research_contract as rc  # noqa: E402

ev = ac.ev
NAME = "research-gate"
SHELL_TOOLS = {"execute_bash", "shell", "execute_cmd", "run_command", "bash"}
READ_CMDS = {"ls", "cat", "head", "tail", "wc", "grep", "rg", "find", "stat", "file", "pwd", "date", "echo"}
GIT_READ = {"log", "show", "diff", "status", "ls-files", "blame", "rev-parse"}
BAD_CHARS = set("><;&|`\n\r")
# Flags that write a file or run a program, per command. Checked on top of the READ_CMDS / GIT_READ allowlist.
# Fail closed: a command or git subcommand not on the allowlist is refused before this list is consulted.
DENY_FLAGS = {
    "find": {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0", "-fprintf", "-fls"},
    "rg": {"--pre", "--pre-glob", "--hostname-bin", "--search-zip", "-z"},
    "file": {"-C", "--compile", "-m", "--magic-file"},
    "git": {"-o", "-c", "--config-env", "--exec-path", "--ext-diff", "--textconv", "--no-index",
            "--open-files-in-pager"},
}
GIT_OUTPUT = "--output"


def _flag_denied(prog: str, words: list[str]) -> bool:
    deny = DENY_FLAGS.get(prog, set())
    for w in words:
        name = w.split("=", 1)[0]
        if name in deny:
            return True
        if prog == "rg" and re.fullmatch(r"-[A-Za-z0-9]*z[A-Za-z0-9]*", w):
            return True  # clustered short flags containing -z (decompressor)
        if prog == "git":
            # git accepts unambiguous abbreviations of long options, so refuse any prefix of --output
            if name.startswith("--") and len(name) >= 4 and GIT_OUTPUT.startswith(name):
                return True
            if name.startswith(GIT_OUTPUT) or (w.startswith("-o") and not w.startswith("--")):
                return True
    return False


def shell_is_read_only(cmd: str) -> bool:
    if not cmd or any(c in BAD_CHARS for c in cmd) or "$(" in cmd or "${" in cmd:
        return False
    try:
        words = shlex.split(cmd)
    except ValueError:
        return False
    if not words:
        return False
    prog = os.path.basename(words[0])
    if prog == "git":
        return len(words) > 1 and words[1] in GIT_READ and not _flag_denied("git", words[1:])
    if prog not in READ_CMDS:
        return False
    return not _flag_denied(prog, words[1:])


def _log_denial(run, tool, reason):
    try:
        with ev.open_private_append(ev.logs_dir() / "research-denials.jsonl") as fh:
            fh.write(json.dumps({"ts": time.time(), "run": run, "tool": tool, "reason": reason}) + "\n")
    except OSError:
        pass


def decide_tool(tool, tool_input, env=None):
    env = os.environ if env is None else env
    run = env.get("ASSISTANT_RESEARCH_RUN", "")
    if not run:
        return True, ""
    allow = [t for t in env.get("ASSISTANT_TOOL_ALLOW", "").split(",") if t]

    def deny(reason):
        _log_denial(run, tool, reason)
        return False, reason

    if tool not in allow:
        return deny("not on the read-only allowlist")
    if tool in SHELL_TOOLS:
        cmd = str((tool_input or {}).get("command") or "")
        if not shell_is_read_only(cmd):
            return deny("shell command is not a plain read")
    elif rc.is_write_class(tool):
        return deny("write-class or send-class tool")
    bdir = env.get("ASSISTANT_BREAKER_DIR")
    if bdir:
        import source_breaker as sb
        if sb.Breaker(bdir, run).deny_if_open(tool):
            return deny("its source is skipped by the circuit breaker")
    counter, limit = env.get("ASSISTANT_RESEARCH_COUNTER"), env.get("ASSISTANT_RESEARCH_LIMIT")
    if not counter or not str(limit or "").isdigit():
        return deny("no usable call budget (fail closed)")
    if rc.guard_call(counter, int(limit)) != "allow":
        return deny(rc.DENY_TEXT)
    return True, ""


def decide(e):
    ok, why = decide_tool(e.tool, e.tool_input)
    if not ok:
        raise ev.Blocked(f"{why}. {rc.DENY_TEXT if 'budget' in why else 'Answer with what you have.'}")
    return None


if __name__ == "__main__":
    ev.run_gate(NAME, decide)

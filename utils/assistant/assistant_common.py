#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Shared helpers for the chat assistant modules: config, entry guard, safe argv, one runner.

  load_cfg(path=None)      -> dict   config/assistant.json merged over built-in defaults (a bad or
                                     missing file means the defaults, which are all inert)
  assistant_off(home, cfg) -> str|None   why the assistant must do nothing now (None = go ahead)
  guard_entry(home=None)   -> bool   True (after printing one line) when an entry point must exit 0
  safe_argv(argv)          -> list   list-form command with a literal program, never a shell
  subprocess_runner(...)   -> RunResult   the only place the assistant starts a process
  Runner is any callable with the same signature, so tests pass a fake and no real agent runs.

The assistant is off when the expiring switch "assistant" (hooks/lib/switch.py) is off, or, only when
controls.honour_hold_for_assistant is true, when the HOLD file (hooks/lib/hold.py) exists.
Called by: every module in utils/assistant/ and utils/controls.py. Stdlib only.
Honest limit: an argv check cannot prove a program is harmless; the operator's allowlist does that.

---
type: code
kind: library
purpose: Config merge, on/off entry guard, argv validation and a single injectable process runner for the assistant
status: draft
pii: none
tags: [scope/assistant, scope/safety]
called_by: [utils/assistant/chat_adapter.py, utils/assistant/answer_pipeline.py, utils/controls.py]
---
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

KIT = Path(__file__).resolve().parent.parent.parent
for _p in (KIT / "hooks" / "lib", KIT / "utils", Path(__file__).resolve().parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import event as ev  # noqa: E402
import hold  # noqa: E402
import switch  # noqa: E402

CFG_NAME = "config/assistant.json"
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "csh", "tcsh", "fish", "cmd", "cmd.exe", "powershell", "pwsh"}

DEFAULTS = {
    "assistant": {"chat_adapter": "", "history_default_hours": 24},
    "controls": {"honour_hold_for_assistant": False},
    "research": {"tiers": {"default": {"calls": 15, "seconds": 300},
                           "trusted": {"calls": 30, "seconds": 600}},
                 "small_talk_uses_default": True,
                 "read_tools": ["fs_read", "read_file", "list_directory", "grep", "glob", "code",
                                "load_resource"]},
    "evidence": {"mode": "strip", "hold_if_removed_over": 3, "path_roots": [], "always_ok_hosts": []},
    "review": {"reviewers": [], "reviser_argv": [], "pass_score": 4.5, "min_dim": 4, "max_revise": 1,
               "timeout_s": 240, "outbox_tool": "assistant_reply"},
    "breaker": {"default_call_limit_s": 20, "per_source_timeout_s": {}, "failures_to_open": 2,
                "open_for_s": 300, "probe_block_s": 3600, "gather_budget_s": 45, "workers": 4,
                "retry_pause_s": 3, "tool_prefixes": {},
                "transient_errors": ["unavailable", "queue full", "temporarily", "try again", "429", "503"]},
    "probe": {"reads": [], "writes": [], "timeout_s": 30,
              "refusal_words": ["denied", "blocked", "forbidden", "not allowed", "refused"]},
    "follow": {"max_links": 3, "per_link_chars": 800, "default_hours": 24, "wide_hours": 168,
               "back_reference_phrases": ["as discussed", "last week", "earlier", "like I said",
                                          "the other day", "previously"]},
    "pipeline": {"enabled": False, "tiers": ["trusted"], "ask_types": ["factual", "research"],
                 "researcher_argv": [], "drafter_argv": [], "daily_run_cap": 20, "stage_timeout_s": 600,
                 "fallback": "light", "allowed_commands": [], "strip_terms": [], "pass_env": [],
                 "operator_channel": "", "external_channels": [], "cost_lane": "assistant-pipeline",
                 "holding_text": "Working on this, will follow up."},
}


@dataclass
class RunResult:
    rc: Optional[int]
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    missing: bool = False


Runner = Callable[..., RunResult]


def _merge(base: dict, over: dict) -> dict:
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict) and k not in ("tiers", "per_source_timeout_s",
                                                                                "tool_prefixes"):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def load_cfg(path=None) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    try:
        if path is not None:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        else:
            data = ev.load_json_config(CFG_NAME, {})
        if isinstance(data, dict):
            _merge(cfg, {k: v for k, v in data.items() if isinstance(v, dict)})
    except (OSError, ValueError):
        pass
    return cfg


def home() -> Path:
    return ev.harness_home()


def assistant_off(root=None, cfg: Optional[dict] = None) -> Optional[str]:
    root = Path(root) if root is not None else home()
    if switch.is_off("assistant", root=root):
        return "the 'assistant' switch is off"
    cfg = cfg if cfg is not None else load_cfg()
    if (cfg.get("controls") or {}).get("honour_hold_for_assistant") and hold.is_held(root):
        return "HOLD is set and controls.honour_hold_for_assistant is true"
    return None


def guard_entry(root=None, cfg: Optional[dict] = None) -> bool:
    """Called first by every assistant CLI. True means: print was done, exit 0, do nothing else."""
    why = assistant_off(root, cfg)
    if why:
        print(f"assistant is off ({why}); nothing was done")
        return True
    return False


def safe_argv(argv) -> list:
    if not isinstance(argv, (list, tuple)) or not argv:
        raise ValueError("argv must be a non-empty list")
    out = []
    for a in argv:
        if not isinstance(a, str) or "\x00" in a:
            raise ValueError("argv items must be strings")
        out.append(a)
    prog = out[0]
    if not prog or prog.strip() != prog or os.path.basename(prog).lower() in SHELLS:
        raise ValueError("argv[0] must be a literal program, not a shell")
    return out


def minimal_env(extra: Optional[dict] = None, pass_names=()) -> dict:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": os.environ.get("LANG", "C.UTF-8")}
    for n in pass_names or ():
        if n in os.environ:
            env[n] = os.environ[n]
    if "HARNESS_HOME" in os.environ:
        env["HARNESS_HOME"] = os.environ["HARNESS_HOME"]
    env.update(extra or {})
    return env


def _txt(b) -> str:
    if b is None:
        return ""
    return b.decode("utf-8", "replace") if isinstance(b, bytes) else str(b)


def subprocess_runner(argv, input_text: str = "", env: Optional[dict] = None, cwd=None,
                      timeout: float = 60) -> RunResult:
    argv = safe_argv(argv)
    env = env if env is not None else minimal_env()
    # Allowlist: a plain program name or path (no option, no NAME=value) that exists on the child's PATH. `env --` only
    # starts it, so the spawn call has a literal program and no shell.
    if argv[0].startswith("-") or "=" in argv[0]:
        raise ValueError("argv[0] must be a plain program name or path")
    if shutil.which(argv[0], path=env.get("PATH")) is None:
        return RunResult(127, "", "tool missing", missing=True)
    try:
        p = subprocess.run(["env", "--", *argv], input=input_text, capture_output=True, text=True, timeout=timeout,
                           env=env, cwd=cwd, shell=False)
        return RunResult(p.returncode, p.stdout or "", p.stderr or "")
    except subprocess.TimeoutExpired as exc:
        return RunResult(None, _txt(exc.stdout), _txt(exc.stderr), timed_out=True)
    except (FileNotFoundError, PermissionError, NotADirectoryError):
        return RunResult(127, "", "tool missing", missing=True)

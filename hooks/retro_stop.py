#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Stop: feed the recursive-learning loop.

Each Stop increments a per-session turn counter (learning/config.json paths.retro_state,
default .kiro/retro/state.json). When analysis is
switched on (HARNESS_RETRO_ANALYZE=1, OFF by default) and the throttle allows it (one analysis
per session per HARNESS_RETRO_THROTTLE_H hours, default 24, and at least HARNESS_RETRO_MIN_TURNS
turns, default 5), it starts a headless analyzer run in the background:

    kiro-cli chat --agent-engine v3 --agent <analyzer> --no-interactive "<instructions>"

The analyzer (default agent: cassandra, override HARNESS_RETRO_AGENT; it must be in
.kiro/agents/, profiles ship it in .kiro/agents-available/, else the run is skipped and logged)
reads the session's
corrections and writes ONE candidate file to paths.pending_dir (default
learning/state/pending/<sid>-t<N>-<epoch>.json, schema learning/schemas/pending.schema.json),
the queue learning/promote.py reads. Nothing is promoted automatically: each candidate needs a
human `--approve <id>`.
The spawned run gets HARNESS_HEADLESS=1 and the V3 engine, so the outbound gate keeps it
draft-only.

Always exits 0 (V3 reads a non-zero Stop exit as "continue"). Fail open.

---
type: code
kind: hook
purpose: Stop hook that feeds the recursive-learning loop
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/hooks]
---
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
import launch  # noqa: E402

NAME = "retro-stop"


def state_file() -> Path:
    f = ev.learning_path("retro_state")
    f.parent.mkdir(parents=True, exist_ok=True)
    return f


def save(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)


def run(e: ev.Event):
    root = Path(e.cwd)
    sid = re.sub(r"[^A-Za-z0-9_-]", "_", e.session_id or "unknown")
    sf = state_file()
    state = json.loads(sf.read_text(encoding="utf-8")) if sf.exists() else {}
    s = state.setdefault(sid, {"turns": 0, "last_analysis": 0})
    s["turns"] = int(s.get("turns", 0)) + 1
    save(sf, state)

    if os.environ.get("HARNESS_RETRO_ANALYZE") != "1":
        return None
    throttle = float(os.environ.get("HARNESS_RETRO_THROTTLE_H", "24")) * 3600
    if s["turns"] < int(os.environ.get("HARNESS_RETRO_MIN_TURNS", "5")):
        return None
    if time.time() - float(s.get("last_analysis", 0)) < throttle:
        return None
    if not shutil.which("kiro-cli"):
        return None
    pending = ev.learning_path("pending_dir")
    pending.mkdir(parents=True, exist_ok=True)
    out = pending / f"{sid}-t{s['turns']}-{int(time.time())}.json"
    requested = os.environ.get("HARNESS_RETRO_AGENT", "cassandra")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", requested):
        ev.log_line("retro-stop.log", "SKIPPED analyzer: HARNESS_RETRO_AGENT is not a plain agent name")
        return None
    # The agent name that reaches the command line is one of the agents installed on disk (a file name found in
    # .kiro/agents/), picked by comparing, never the environment text itself.
    installed = {p.stem for d in (root / ".kiro" / "agents", Path.home() / ".kiro" / "agents")
                 if d.is_dir() for p in d.glob("*.json")}
    agent = next((n for n in sorted(installed) if n == requested), None)
    if agent is None:
        # Profiles install the analyzer to .kiro/agents-available/, which Kiro does not load.
        ev.log_line("retro-stop.log", f"SKIPPED analyzer: agent '{requested}' is not in .kiro/agents/ "
                    "(move it from .kiro/agents-available/ or set HARNESS_RETRO_AGENT)")
        return None
    prompt = (f"Analyze session {sid}: find user corrections and repeated mistakes. "
              f"Write ONE JSON candidate file to {out} in the format of "
              "learning/schemas/pending.schema.json ({\"instincts\": [{\"trigger\", \"do\", "
              "\"dont\", \"severity\"}]}); write the whole file in one write, read it back and "
              "rewrite it if it is not valid JSON. "
              "Propose only; never edit steering or learned rules directly.")
    env = dict(os.environ, HARNESS_HEADLESS="1", HARNESS_RETRO_ANALYZE="0")
    # --agent-engine v3: a --no-interactive run otherwise defaults to the V2 engine, which loads
    # none of the kit's hooks, so HARNESS_HEADLESS would gate nothing (threat T34).
    # launch.popen: program `kiro-cli` only (fixed name), resolved once to an absolute path, no shell.
    launch.popen(["kiro-cli", "chat", "--agent-engine", "v3", "--agent", agent, "--no-interactive", prompt],
                 names=("kiro-cli",), cwd=str(root),
                 env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL, start_new_session=True)
    s["last_analysis"] = time.time()
    save(sf, state)
    return None


if __name__ == "__main__":
    ev.run_observer(NAME, run)

#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Start the commands that session tools run, from a fixed list of programs, with no shell.

Several tools run a command written in a config file (a remote pull, a tab title, a verb template, a day-tick step).
`run(argv, ...)` and `start(argv, ...)` take the program NAME as `argv[0]` plus its arguments and pick one spawn call
whose first argv items are string literals. Allowed programs: `tmux`, `ssh`, `git`, `osascript` (each started directly)
and `python3` (started through a literal `env --`). Any other program is refused with PermissionError before anything
starts (fail closed). To allow another program, add a literal spawn line for it in `start()` below: that is the documented extension point.
Also refused: an empty argv, a non-string item, a NUL byte, a first item that starts with `-` or holds `=` (env would read
it as an option or an assignment). python3 not on PATH raises FileNotFoundError, as a direct spawn does.
Both errors are OSError, which the callers already handle. Nothing derived from session or ledger text reaches `argv[0]`.
Called by: utils/asks.py, utils/confirm.py, utils/day_tick.py, utils/delegations.py, utils/done_review.py,
utils/remote_tabs.py, utils/retire.py, utils/say.py, tests/test_argv_guard.py. Stdlib only.

---
type: code
kind: library
purpose: Allowlisted, shell-free spawn of the programs session tools need, one literal call per program
status: active
date: 2026-12-11
pii: none
tags: [scope/utils, topic/security]
called_by: [utils/asks.py, utils/confirm.py, utils/day_tick.py, utils/delegations.py, utils/done_review.py, utils/remote_tabs.py, utils/retire.py, utils/say.py, tests/test_argv_guard.py]
---
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass

BUILTIN = ("tmux", "ssh", "git", "osascript", "python3")


def _check(argv) -> str:
    if not isinstance(argv, (list, tuple)) or not argv or not all(isinstance(a, str) and "\x00" not in a for a in argv):
        raise PermissionError("refused: argv must be a non-empty list of strings")
    prog = argv[0]
    if not prog or prog != prog.strip() or prog.startswith("-") or "=" in prog:
        raise PermissionError("refused: first item must be a plain program name or path")
    if prog not in BUILTIN:
        raise PermissionError(f"refused: program {prog[:60]!r} is not allowed (allowed: {', '.join(BUILTIN)}). "
                              "To run another program, add a literal spawn line for it in utils/argv_guard.py start().")
    return prog


def start(argv, path: str | None = None, **kw) -> subprocess.Popen:
    """Start an allowed program (Popen keywords in kw). One literal call per program. Called by: run, day_tick.py."""
    prog = _check(argv)
    rest = list(argv[1:])
    if prog == "tmux":
        return subprocess.Popen(["tmux", *rest], **kw)
    if prog == "ssh":
        return subprocess.Popen(["ssh", *rest], **kw)
    if prog == "git":
        return subprocess.Popen(["git", *rest], **kw)
    if prog == "osascript":
        return subprocess.Popen(["osascript", *rest], **kw)
    if shutil.which(prog, path=path) is None:
        raise FileNotFoundError(prog)
    return subprocess.Popen(["env", "--", "python3", *rest], **kw)  # _check allowed only python3 to get here



@dataclass(frozen=True)
class Result:
    """What run() returns: the same fields callers read from subprocess.run (args, returncode, stdout, stderr).

    A plain record, so building it never starts a process. Called by: run.
    """
    args: tuple
    returncode: int
    stdout: object = None
    stderr: object = None

def run(argv, path: str | None = None, input=None, timeout=None, capture_output=False, text=False, **kw):
    """subprocess.run for an allowed program: returns a Result (args, returncode, stdout, stderr), raises TimeoutExpired after killing it."""
    if capture_output:
        kw.setdefault("stdout", subprocess.PIPE)
        kw.setdefault("stderr", subprocess.PIPE)
    if input is not None:
        kw.setdefault("stdin", subprocess.PIPE)
    if text:
        kw["text"] = True
    with start(argv, path=path, **kw) as p:
        try:
            out, err = p.communicate(input, timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        except BaseException:
            p.kill()
            raise
    return Result(tuple(argv), p.returncode, out, err)

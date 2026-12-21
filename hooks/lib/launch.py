#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Start a program the operator chose, only after it passes a fixed list or the operator's own allowlist file.

Some kit code must start a program whose name or path is not a string literal: the OpenCode binary named with
`--opencode`, `kiro-cli` found on PATH, the interpreter that is running the script, the operator's credential
check (`HARNESS_CRED_CHECK`). A plain `subprocess.run([name, ...])` there would run anything the name points at.
This module is the one guard for those calls, in the same spirit as `utils/argv_guard.py`:

  * list-form argv, no shell, ever. A string argv, an empty argv, a NUL byte, a program that starts with `-` or
    holds `=` or has edge spaces is refused with PermissionError before anything starts.
  * The program is resolved ONCE to an absolute path (`shutil.which` for a bare name, `os.path.abspath` for a
    path) and the resolved file must exist and be executable. The spawn then uses that absolute path, never a
    PATH-relative name. The spawn is `["env", "--", <absolute path>, ...]`: the first two items are literals, so
    no environment variable can name the program that env starts, and `--` stops env reading the path as an
    option. The word `env` itself is still found through PATH, so a PATH that an attacker controls can change
    which `env` runs (the same holds for the literal `env` in utils/argv_guard.py). On a host whose PATH you
    do not trust, change the three spawn lines below to `/usr/bin/env`.
  * The resolved program must pass ONE of two checks, otherwise PermissionError (fail closed):
      1. its file name is in the caller's `names` tuple, and every item of `names` must itself be in `FIXED`
         below (the fixed list: `kiro-cli`, `opencode`, `node`, `litellm`, `git`); or
      2. its real path is listed in the operator allowlist file `config/operator-programs.txt` (one absolute
         path or bare program name per line, `#` comments; a bare name is resolved with PATH and the real path
         is what is compared). The file SHIPS EMPTY (only comments). Missing, unreadable or empty means nothing
         is allowed by it. Only the operator's own check (`HARNESS_CRED_CHECK`) uses check 2 alone.
  * `run_python(args)` starts the interpreter that is running this script (`sys.executable`, resolved the same
    way); it needs no allowlist because it is the running process itself, not a name read from anywhere.

To add a program for the credential check, put its absolute path in `config/operator-programs.txt`. To add a
program to the fixed list, change `FIXED` here and add a test: a list in code is a review, an env var is not.
Honest limit: this stops a changed name or environment from starting some other program. It cannot tell a good
`opencode` file from a bad one at an allowed path, and an agent that can write config/ or the file you list can
list its own program (deny writes to config/ and .harness/, hardening step 3). Two more edges. The fixed-name
check (1) compares the file name of the path as given, not of the real file: a symlink named `git` that points
at any program passes check 1, so keep PATH and the folders on it writable only by you. The allowlist check (2)
compares real paths and has no such gap. `HARNESS_HOME` moves the allowlist file; whoever can set it can also
set `HARNESS_CRED_CHECK`, so it is part of the same trust boundary as the environment you start the harness in.

Called by: hooks/retro_stop.py, hooks/session_start.py, adapters/opencode/check_opencode.py,
adapters/opencode/install_opencode.py, smoke.py, tests/test_launch.py. Stdlib only.

---
type: code
kind: library
purpose: Guarded start of operator-chosen programs: fixed names or an operator allowlist file, absolute path, no shell
status: active
date: 2026-12-17
pii: none
tags: [scope/hooks, topic/security]
called_by: [hooks/retro_stop.py, hooks/session_start.py, adapters/opencode/check_opencode.py, adapters/opencode/install_opencode.py, smoke.py, tests/test_launch.py]
---
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

FIXED = ("kiro-cli", "opencode", "node", "litellm", "git")
ALLOWLIST_REL = "config/operator-programs.txt"


def _home() -> Path:
    env = os.environ.get("HARNESS_HOME")
    return Path(env) if env else Path(__file__).resolve().parent.parent.parent


def operator_programs(home=None) -> set:
    """Real paths listed in config/operator-programs.txt. Missing or unreadable file: empty set (nothing allowed)."""
    f = Path(home or _home()) / ALLOWLIST_REL
    try:
        text = f.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return set()
    out = set()
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or "\x00" in line:
            continue
        found = line if os.path.isabs(line) else shutil.which(line)
        if found:
            out.add(os.path.realpath(found))
    return out


def _shape(argv) -> None:
    if not isinstance(argv, (list, tuple)) or not argv or not all(isinstance(a, str) and "\x00" not in a for a in argv):
        raise PermissionError("refused: argv must be a non-empty list of strings")
    prog = argv[0]
    if not prog or prog != prog.strip() or prog.startswith("-") or "=" in prog:
        raise PermissionError("refused: first item must be a plain program name or path")


def resolve(prog: str, names=(), home=None, allow_operator: bool = True) -> str:
    """Absolute path of `prog` if it is allowed, else PermissionError; FileNotFoundError if it is not an executable file."""
    _shape([prog])
    bad = [n for n in names if n not in FIXED]
    if bad:
        raise ValueError(f"names not in launch.FIXED: {bad}")
    found = shutil.which(prog) if os.sep not in prog else prog
    if not found:
        raise FileNotFoundError(prog)
    path = os.path.abspath(found)      # one absolute path for the spawn, never a PATH-relative name
    if not (os.path.isfile(path) and os.access(path, os.X_OK)):
        raise FileNotFoundError(prog)
    if os.path.basename(path) in names:
        return path
    if allow_operator and os.path.realpath(path) in operator_programs(home):
        return path
    raise PermissionError(
        f"refused: program {prog[:60]!r} is not allowed (fixed names: {', '.join(names) or 'none'}; "
        f"operator allowlist: {ALLOWLIST_REL}, which ships empty). List its absolute path there to allow it.")


def popen(argv, names=(), home=None, **kw) -> subprocess.Popen:
    """Start an allowed program (Popen keywords in kw). Called by: hooks/retro_stop.py, adapters/opencode/check_opencode.py"""
    _shape(argv)
    exe = resolve(argv[0], names, home)
    return subprocess.Popen(["env", "--", exe, *argv[1:]], **kw)


def run(argv, names=(), home=None, **kw):
    """subprocess.run for an allowed program. Called by: hooks/session_start.py, adapters/opencode/*.py"""
    _shape(argv)
    exe = resolve(argv[0], names, home)
    return subprocess.run(["env", "--", exe, *argv[1:]], **kw)


def run_python(args, **kw):
    """Run the interpreter that runs this script with args (a list). Called by: smoke.py, adapters/opencode/check_opencode.py"""
    _shape(["python3", *args])
    exe = os.path.abspath(sys.executable)
    if not (os.path.isfile(exe) and os.access(exe, os.X_OK)):
        raise FileNotFoundError(exe)
    return subprocess.run(["env", "--", exe, *args], **kw)

# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Best-effort shell command parsing for the commit and egress gates.

commands(cmd) splits a shell string into simple commands (argv lists) at ; && || | & and
newlines, follows `sh|bash|zsh -c "<script>"`, `eval`, `$(...)` and backticks, strips leading
VAR=value assignments (kept in .env) and wrapper commands (env, command, exec, nohup, time,
nice, timeout, xargs, sudo), and tracks `cd DIR` for later commands.

Limits (why this is best-effort, not a boundary): variables, aliases, functions, scripts on
disk, here-docs, and interpreters (python -c, node -e) can hide any command. The gates use
this to catch the common and confirmed bypass forms; sandboxing is the real control.
Stdlib only.

---
type: code
kind: lib
purpose: Best-effort shell command parsing for the commit and egress gates
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/lib]
---
"""
from __future__ import annotations

import os
import re
import shlex
from pathlib import Path
from typing import Dict, List, Optional

SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
WRAPPERS = {"command", "exec", "nohup", "time", "builtin", "noglob"}
OPT_WRAPPERS = {"env", "nice", "timeout", "xargs", "sudo", "doas", "stdbuf", "ionice"}
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SUBST = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
MAX_DEPTH = 4


class Cmd:
    """One simple command: argv (wrappers stripped), env assignments, working directory."""

    def __init__(self, argv: List[str], env: Dict[str, str], cwd: Path):
        self.argv, self.env, self.cwd = argv, env, cwd

    @property
    def name(self) -> str:
        return os.path.basename(self.argv[0]) if self.argv else ""

    def __repr__(self) -> str:  # pragma: no cover
        return f"Cmd({self.argv!r}, cwd={self.cwd})"


class ParseError(ValueError):
    pass


def _tokens(cmd: str) -> List[str]:
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError as exc:  # unbalanced quotes
        raise ParseError(str(exc)) from exc


def _unwrap(argv: List[str], env: Dict[str, str]) -> List[str]:
    changed = True
    while argv and changed:
        changed = False
        while argv and ASSIGN.match(argv[0]):
            k, _, v = argv[0].partition("=")
            env[k] = v
            argv = argv[1:]
            changed = True
        if not argv:
            break
        base = os.path.basename(argv[0])
        if base in WRAPPERS:
            argv, changed = argv[1:], True
        elif base in OPT_WRAPPERS:
            rest = argv[1:]
            while rest and (rest[0].startswith("-") or ASSIGN.match(rest[0])
                            or (base == "timeout" and re.fullmatch(r"[\d.]+[smhd]?", rest[0]))):
                if ASSIGN.match(rest[0]):
                    k, _, v = rest[0].partition("=")
                    env[k] = v
                elif rest[0] in ("-u", "-n", "-C", "-g", "-s", "-k", "-p", "-I", "-L", "-P") and len(rest) > 1:
                    rest = rest[1:]
                rest = rest[1:]
            argv, changed = rest, True
    return argv


def commands(cmd: str, cwd: Path, depth: int = 0) -> List[Cmd]:
    """Every simple command in cmd (recursing into sh -c, eval and substitutions)."""
    out: List[Cmd] = []
    if depth > MAX_DEPTH or not cmd:
        return out
    for m in SUBST.finditer(cmd):
        out.extend(commands(m.group(1) or m.group(2) or "", cwd, depth + 1))
    seg: List[str] = []
    cur = cwd
    for tok in _tokens(cmd) + [";"]:
        if tok and set(tok) <= set(";&|()<>"):
            if seg:
                env: Dict[str, str] = {}
                argv = _unwrap(seg, env)
                if argv:
                    base = os.path.basename(argv[0])
                    if base == "cd" and len(argv) > 1:
                        cur = (cur / os.path.expanduser(argv[1])).resolve()
                    elif base in SHELLS:
                        script = _shell_script(argv)
                        if script is not None:
                            out.extend(commands(script, cur, depth + 1))
                    elif base == "eval":
                        out.extend(commands(" ".join(argv[1:]), cur, depth + 1))
                    out.append(Cmd(argv, env, cur))
            seg = []
        else:
            seg.append(tok)
    return out


def _shell_script(argv: List[str]) -> Optional[str]:
    for i, a in enumerate(argv[1:], 1):
        if a.startswith("-") and not a.startswith("--") and "c" in a[1:]:
            return argv[i + 1] if i + 1 < len(argv) else ""
        if not a.startswith("-"):
            return None
    return None

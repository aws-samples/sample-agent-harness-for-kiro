#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PreToolUse gate: scan staged files before the agent runs `git commit`.

The agent-side twin of hooks/git/pre-commit. Both call hooks/lib/scan.py, so a commit made by
the agent and a commit made by a human hit the same secret / PII / pii-label checks.

Detection parses the shell command (hooks/lib/shellparse.py) instead of matching a regex, so
these forms are all seen as a commit: `/usr/bin/git commit`, `git -C dir -c k=v commit`,
`sh -c "git commit"`, `cd repo && git commit`, `$(git commit ...)`, env/command/exec wrappers,
and a `git -c alias.x=commit x` alias. A python/node one-liner that mentions git and commit is
treated as a commit too.

Always blocked (skipping the pre-commit scan):
  * `git commit --no-verify` / `-n` (also inside a short-option cluster such as `-nm`)
  * `-c core.hooksPath=...`, `--config-env=core.hooksPath=...`, GIT_CONFIG_* env overrides
  * `git config core.hooksPath <path>` (redirecting hooks for later commits)
Then the gate refuses if its own code/config changed since install (hooks/lib/integrity.py),
and finally scans the staged files of every repo a commit targets.

Why: every commit is checked for real customer data (including test fixtures built from live
sources), and each commit holds only the files you meant to stage. The gate also prints what is
staged so the agent can see foreign files before they land.
Best-effort: scripts on disk, variables and aliases defined elsewhere can still hide a commit;
the git pre-commit hook (copied, hash-pinned by install.py) is the second line.
Fail closed: any error in this gate blocks (see hooks/lib/event.py).

---
type: code
kind: gate
purpose: PreToolUse gate that scans staged files before the agent runs git commit
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/gates]
---
"""
from __future__ import annotations

import os
import re
import shlex
import sys
from pathlib import Path
from typing import List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
import integrity  # noqa: E402
import scan  # noqa: E402
import shellparse  # noqa: E402

NAME = "commit-gate"
SHELL_TOOLS = {"execute_bash", "shell", "execute_cmd", "run_command", "execute_pwsh"}
INTERPRETERS = {"python", "python3", "node", "perl", "ruby", "deno", "bun"}
# git global options that take a separate value
GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env",
                     "--exec-path", "--super-prefix", "--list-cmds"}
# git commit options that take a separate value (so `-m -n` is a message, not --no-verify)
COMMIT_WITH_VALUE = {"-m", "-F", "-C", "-c", "-t", "--message", "--file", "--template",
                     "--reuse-message", "--reedit-message", "--author", "--date", "--cleanup",
                     "--fixup", "--squash", "--trailer", "--pathspec-from-file", "-S",
                     "--gpg-sign", "-u", "--untracked-files"}
SHORT_WITH_VALUE = set("mFCct")
HOOKS_PATH = "core.hookspath"
NO_VERIFY_MSG = ("--no-verify/-n skips the git pre-commit scan. Commit without it; if the scan "
                 "blocks, fix the finding (remove or placeholder the value) and re-stage.")
HOOKS_PATH_MSG = ("overriding core.hooksPath disables the git pre-commit scan. Commit without "
                  "the override.")


def _parse_git(c: shellparse.Cmd) -> Tuple[Optional[Path], List[str], bool]:
    """(repo dir, bypass problems, is_commit) for one git command."""
    argv, repo, problems = c.argv, c.cwd, []
    aliases = {}
    for k, v in c.env.items():
        if k.startswith("GIT_CONFIG") and HOOKS_PATH in (k + v).lower():
            problems.append(HOOKS_PATH_MSG)
    i = 1
    while i < len(argv) and argv[i].startswith("-"):
        a = argv[i]
        key, eq, val = a.partition("=")
        if key in GLOBAL_WITH_VALUE and not eq:
            val = argv[i + 1] if i + 1 < len(argv) else ""
            i += 1
        if key == "-C":
            repo = (repo / os.path.expanduser(val)).resolve()
        elif key in ("-c", "--config-env"):
            ck, _, cv = val.partition("=")
            if ck.lower() == HOOKS_PATH:
                problems.append(HOOKS_PATH_MSG)
            if ck.lower().startswith("alias."):
                aliases[ck[len("alias."):]] = cv
        i += 1
    if i >= len(argv):
        return repo, problems, False
    sub, rest = argv[i], argv[i + 1:]
    if sub in aliases:
        expansion = shellparse_split(aliases[sub])
        if "commit" not in expansion:
            return repo, problems, False
        rest = expansion[expansion.index("commit") + 1:] + rest
        sub = "commit"
    if sub == "config":
        low = [x.lower() for x in rest]
        if HOOKS_PATH in low and not {"--get", "--unset", "--list", "-l", "--get-all",
                                      "--unset-all"} & set(low):
            problems.append(HOOKS_PATH_MSG)
        return repo, problems, False
    if sub != "commit":
        return repo, problems, False
    j = 0
    while j < len(rest):
        a = rest[j]
        if a == "--":
            break
        if a.startswith("--"):
            key = a.split("=", 1)[0]
            if len(key) >= 6 and "--no-verify".startswith(key):
                problems.append(NO_VERIFY_MSG)
            elif key in COMMIT_WITH_VALUE and "=" not in a:
                j += 1
        elif a.startswith("-") and len(a) > 1:
            if a in COMMIT_WITH_VALUE:
                j += 1
            else:
                for ch in a[1:]:
                    if ch == "n":
                        problems.append(NO_VERIFY_MSG)
                        break
                    if ch in SHORT_WITH_VALUE:
                        break
        j += 1
    return repo, problems, True


def shellparse_split(text: str) -> List[str]:
    try:
        return shlex.split(text.lstrip("!"))
    except ValueError:
        return text.split()


def find_commits(cmd: str, cwd: Path) -> Tuple[List[Path], List[str]]:
    """(repos a commit targets, bypass problems). Falls back to a regex on parse errors."""
    repos: List[Path] = []
    problems: List[str] = []
    try:
        parsed = shellparse.commands(cmd, cwd)
    except shellparse.ParseError:
        if re.search(r"\bgit\b", cmd) and re.search(r"\bcommit\b", cmd):
            repos.append(cwd)
        if re.search(r"--no-verify|\s-[A-Za-z]*n\b", cmd):
            problems.append(NO_VERIFY_MSG)
        if HOOKS_PATH in cmd.lower():
            problems.append(HOOKS_PATH_MSG)
        return repos, problems
    for c in parsed:
        if c.name in ("git", "git.exe"):
            repo, probs, is_commit = _parse_git(c)
            problems.extend(probs)
            if is_commit and repo not in repos:
                repos.append(repo)
        elif c.name in INTERPRETERS or re.match(r"python3(\.\d+)?$", c.name):
            code = " ".join(c.argv[1:])
            if re.search(r"git\W+commit", code):
                if c.cwd not in repos:
                    repos.append(c.cwd)
                if "--no-verify" in code or HOOKS_PATH in code.lower():
                    problems.append(NO_VERIFY_MSG)
    return repos, sorted(set(problems))


def decide(e: ev.Event):
    if e.tool not in SHELL_TOOLS:
        return None
    cmd = str(e.tool_input.get("command") or "")
    repos, problems = find_commits(cmd, Path(e.cwd))
    if problems:
        raise ev.Blocked(" ".join(problems))
    if not repos:
        return None
    changed = integrity.changed_files(ev.harness_home())
    if changed:
        raise ev.Blocked(integrity.message(changed))
    notes = []
    for repo in repos:
        findings = scan.scan_staged(repo)
        if findings:
            shown = "; ".join(findings[:10])
            more = f" (+{len(findings) - 10} more)" if len(findings) > 10 else ""
            raise ev.Blocked(f"staged files fail the commit scan: {shown}{more}. Remove or "
                             "placeholder the values (example.com, synthetic names) and re-stage.")
        staged = scan.staged_files(repo)
        notes.append(f"{', '.join(staged[:20]) or '(nothing)'}")
    return f"commit scan clean; staged: {'; '.join(notes)}"


if __name__ == "__main__":
    ev.run_gate(NAME, decide, SHELL_TOOLS)

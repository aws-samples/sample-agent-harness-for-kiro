#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Week-close sweep: one read-only table that proves the week is closed, or says what it could not prove.

    python3 utils/sweep.py [--json] [--only repos,host] [--config PATH] [--repo PATH ...]
    python3 utils/sweep.py --apply ID[,ID]     # only ids listed under "apply" in config/sweep.json

Checks: every configured repo (dirty tracked files, commits on no remote, HEAD on every remote, stashes,
untracked files) and host pressure (see host_metrics.py). Each check goes through one bounded runner
(timeout, closed stdin, never raises). A missing binary, a timeout, an unreadable answer or a repo that
cannot be inspected is NOT EXECUTED, never PASS: the sweep says "cannot prove it", not "fine".
Allowlist: the sweep starts only fixed git/host/tmux command shapes (see refusal()); the "apply" commands
are checked against the same list and refused otherwise (the one extra shape is `git -C <path> push <remote>`).
Proposed actions are printed and never run. Exit 0 closed, 1 any FAIL, 3 no FAIL but a check did not run.

---
type: code
kind: cli
purpose: Run the week-close sweep, print one table, and report NOT EXECUTED for any check that could not run
status: active
date: 2026-12-07
pii: none
tags: [scope/utils, topic/week-close, topic/fail-loud]
called_by: [workflows/week-close-sweep.md, .kiro/skills/week-close-sweep/SKILL.md, tests/test_sweep.py]
---
Called by: workflows/week-close-sweep.md, .kiro/skills/week-close-sweep/SKILL.md, tests/test_sweep.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import host_metrics  # noqa: E402

KIT = Path(__file__).resolve().parents[1]
CONFIG = KIT / "config" / "sweep.json"
PASS, WARN, FAIL, NE = "PASS", "WARN", "FAIL", "NOT EXECUTED"
AREAS = ("repos", "host")
HEADLESS_ENV = ("CI", "HARNESS_HEADLESS", "KIRO_NON_INTERACTIVE")
HOST_CMD = ["python3", str(Path(__file__).resolve().parent / "host_metrics.py")]

# ---- the allowlist: the only commands this module will start -------------------------------------------
# Fixed binaries and exact argument shapes. Everything else is refused (status "refused"), whether it
# comes from a check in this file or from config/sweep.json "apply". Values that may vary: the repo path
# after "-C" (not starting with "-") and a remote name matching REMOTE_RE.
REMOTE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
GIT_READ = {  # argv after: git -C <path>
    ("rev-parse", "--is-inside-work-tree"), ("rev-parse", "--verify", "HEAD"), ("status", "--porcelain"),
    ("status", "-sb"), ("branch", "--show-current"), ("stash", "list"), ("remote",),
    ("log", "--branches", "--not", "--remotes", "--oneline"),
}
FIXED = {  # whole argv, exact
    ("uptime",), ("vm_stat",), ("sysctl", "-n", "hw.memsize"), ("sysctl", "-n", "vm.swapusage"),
    ("ps", "-A", "-o", "%cpu="), ("ps", "-A", "-o", "pid,%cpu,%mem,comm"), ("tmux", "list-sessions"),
}


def refusal(argv, apply: bool = False) -> str | None:
    """Why argv is not allowed, or None when it matches the allowlist. apply=True also allows `git -C <path> push <remote>`."""
    if not (isinstance(argv, (list, tuple)) and argv and all(isinstance(x, str) and "\0" not in x for x in argv)):
        return "not a list of strings"
    a = list(argv)
    if a == list(HOST_CMD) or tuple(a) in FIXED:
        return None
    if len(a) >= 4 and a[0] == "git" and a[1] == "-C" and a[2] and not a[2].startswith("-"):
        rest = tuple(a[3:])
        if rest in GIT_READ:
            return None
        if len(rest) == 5 and rest[:4] == ("for-each-ref", "--contains", "HEAD", "--count=1") \
                and re.fullmatch(r"refs/remotes/" + REMOTE_RE.pattern + "/", rest[4]):
            return None
        if apply and len(rest) == 2 and rest[0] == "push" and REMOTE_RE.fullmatch(rest[1]):
            return None
    return "not on the allowlist (fixed git/host/tmux shapes only)"


DEFAULTS = {"repos": ["."], "timeouts_s": {"git": 30, "host": 20}, "host_limits": {}, "apply": {}}


@dataclass
class Result:
    """One table row. result is PASS, WARN, FAIL or NOT EXECUTED."""
    area: str
    check: str
    result: str
    evidence: str = ""
    action: str = ""      # proposed command, printed only
    action_id: str = ""   # stable slug; only ids listed under "apply" in config can ever run


@dataclass
class Run:
    """Outcome of one bounded subprocess: status is ok, timeout, missing, error or refused (not on the allowlist, nothing started)."""
    status: str
    rc: int = 0
    out: str = ""
    err: str = ""

    @property
    def ok(self) -> bool:
        """True when the process ran to completion with exit code 0."""
        return self.status == "ok" and self.rc == 0


def run(cmd: list[str], timeout: int = 30, cwd: str | Path | None = None, apply: bool = False) -> Run:
    """Run cmd if it is on the allowlist (see refusal), else return status "refused" and start nothing. Never raises."""
    why = refusal(cmd, apply)
    if why:
        return Run("refused", err=f"refused: {why}: {' '.join(map(str, cmd))[:120]}")
    return _spawn(cmd, timeout, cwd)


def _spawn(cmd: list[str], timeout: int = 30, cwd: str | Path | None = None) -> Run:
    """Bounded runner: timeout, closed stdin. Never raises. Callers must have checked the allowlist. Read-only git: no optional index lock, no prompts."""
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    kw = dict(capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env, stdin=subprocess.DEVNULL)
    prog, rest = cmd[0], list(cmd[1:])
    try:
        # One call per allowlisted program, each with a literal program name (the allowlist is refusal()).
        if prog == "git":
            p = subprocess.run(["git", *rest], **kw)
        elif prog == "python3":   # only HOST_CMD gets here (refusal()); env -- is a launcher, the allowlist is the control
            p = subprocess.run(["env", "--", "python3", *rest], **kw)
        elif prog == "tmux":
            p = subprocess.run(["tmux", *rest], **kw)
        elif prog == "ps":
            p = subprocess.run(["ps", *rest], **kw)
        elif prog == "sysctl":
            p = subprocess.run(["sysctl", *rest], **kw)
        elif prog == "vm_stat":
            p = subprocess.run(["vm_stat", *rest], **kw)
        elif prog == "uptime":
            p = subprocess.run(["uptime", *rest], **kw)
        else:
            return Run("refused", err=f"refused: {prog} is not an allowlisted program")
    except subprocess.TimeoutExpired:
        return Run("timeout", err=f"timed out after {timeout}s")
    except FileNotFoundError as e:
        return Run("missing", err=str(e))
    except (OSError, ValueError) as e:
        return Run("error", err=str(e))
    return Run("ok", p.returncode, p.stdout or "", p.stderr or "")


def ne(area: str, check: str, why: str) -> Result:
    """Build a NOT EXECUTED Result."""
    return Result(area, check, NE, why.strip()[:160])


def ne_from(area: str, check: str, r: Run) -> Result:
    """Build a NOT EXECUTED Result from a Run that did not complete cleanly."""
    text = (r.err or r.out).strip()
    last = text.splitlines()[-1] if text else "no output"
    return ne(area, check, f"{r.status} rc={r.rc}: {last}")


def load_config(path: Path | None = None) -> dict:
    """Read the JSON config over DEFAULTS. A missing file uses DEFAULTS; an unreadable one raises ValueError."""
    cfg = {k: (dict(v) if isinstance(v, dict) else list(v)) for k, v in DEFAULTS.items()}
    p = Path(path) if path else CONFIG
    if p.exists():
        try:
            data = json.loads(p.read_text())
        except (OSError, ValueError) as e:
            raise ValueError(f"cannot read {p}: {e}") from e
        if not isinstance(data, dict):
            raise ValueError(f"{p} must hold a JSON object")
        cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    if not (isinstance(cfg["repos"], list) and all(isinstance(x, str) for x in cfg["repos"])):
        raise ValueError("repos must be a list of paths")
    if not (isinstance(cfg["apply"], dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in cfg["apply"].items())):
        raise ValueError("apply must map action ids to command strings")
    cfg["timeouts_s"] = {**DEFAULTS["timeouts_s"], **(cfg["timeouts_s"] or {})}
    return cfg


def one_repo(path_str: str, timeout: int = 30) -> Result:
    """Check one repo: committed, pushed to every remote, stashes and untracked files counted. Read-only."""
    area = "repos"
    path = Path(path_str).expanduser()
    name = path.resolve().name or path_str
    if not path.is_dir():
        return ne(area, name, f"{path_str} is not a directory here")

    def git(*a: str) -> Run:
        return run(["git", "-C", str(path), *a], timeout)

    top = git("rev-parse", "--is-inside-work-tree")
    if not top.ok or top.out.strip() != "true":
        return ne_from(area, name, top) if not top.ok else ne(area, name, "not a git work tree")
    st = git("status", "--porcelain")
    if not st.ok:
        return ne_from(area, name, st)
    lines = [ln for ln in st.out.splitlines() if ln.strip()]
    dirty = [ln[3:] for ln in lines if not ln.startswith("??")]
    untracked = len(lines) - len(dirty)
    br = git("branch", "--show-current").out.strip() or "(detached)"
    stash_run = git("stash", "list")
    if not stash_run.ok:
        return ne_from(area, name, stash_run)
    stash = len([ln for ln in stash_run.out.splitlines() if ln.strip()])
    head = git("rev-parse", "--verify", "HEAD")
    if not head.ok:
        if dirty:
            return Result(area, name, FAIL, f"{br}: no commits yet, {len(dirty)} dirty tracked", f"git -C {shlex.quote(str(path))} status -sb")
        return Result(area, name, WARN, f"{br}: no commits yet, nothing to back up")
    rem = git("remote")
    if not rem.ok:
        return ne_from(area, name, rem)
    remotes = rem.out.split()
    unpushed: list[str] = []
    if remotes:
        ub = git("log", "--branches", "--not", "--remotes", "--oneline")
        if not ub.ok:
            return ne_from(area, name, ub)
        unpushed = [ln for ln in ub.out.splitlines() if ln.strip()]
    q = shlex.quote(str(path))
    if dirty or unpushed:
        ev = f"{br}: {len(dirty)} dirty tracked" + (f" ({', '.join(dirty[:2])})" if dirty else "") + f", {len(unpushed)} on no remote"
        return Result(area, name, FAIL, ev, f"git -C {q} status -sb")
    if not remotes:
        return Result(area, name, WARN, f"{br}: clean but no remote, cannot prove it is backed up")
    missing = []
    for r in remotes:
        c = git("for-each-ref", "--contains", "HEAD", "--count=1", f"refs/remotes/{r}/")
        if not c.ok:
            return ne_from(area, name, c)
        if not c.out.strip():
            missing.append(r)
    if missing or untracked or stash:
        parts = ([f"HEAD not on remote {', '.join(missing)}"] if missing else []) + [f"{untracked} untracked", f"{stash} stashes"]
        act = f"git -C {q} push {shlex.quote(missing[0])}" if missing else f"git -C {q} status -sb"
        return Result(area, name, WARN, f"{br}: " + ", ".join(parts), act)
    return Result(area, name, PASS, f"{br}: clean, HEAD on every remote (as of the last fetch)")


def host_check(limits: dict | None, timeout: int = 20) -> Result:
    """Run host_metrics.py through the bounded runner and grade it. Unreadable or ungradable is NOT EXECUTED."""
    area, check = "host", "pressure"
    try:
        lim = host_metrics.merge_limits(limits)
    except ValueError as e:
        return ne(area, check, str(e))
    r = run(HOST_CMD, timeout)
    if not r.ok:
        return ne_from(area, check, r)
    try:
        m = json.loads(r.out.strip().splitlines()[-1])
        if not isinstance(m, dict):
            raise ValueError("not an object")
    except (ValueError, IndexError):
        return ne(area, check, "malformed answer from host_metrics.py")
    g = host_metrics.grade(m, lim)
    shown = ", ".join(f"{k}={m.get(k)}" for k in lim if m.get(k) is not None)
    if g["level"] == "unknown":
        return ne(area, check, "cannot read " + ", ".join(g["unknown"]))
    if g["level"] == "red":
        hot = ", ".join(k for k, v in g["metrics"].items() if v == "red")
        return Result(area, check, FAIL, f"red: {hot} ({shown})", "find the heaviest process: ps -A -o pid,%cpu,%mem,comm | sort -k2 -nr | head")
    if g["level"] == "amber":
        hot = ", ".join(k for k, v in g["metrics"].items() if v == "amber")
        return Result(area, check, WARN, f"amber: {hot} ({shown})")
    return Result(area, check, PASS, f"green ({shown})")


def collect(cfg: dict, only: set[str] | None = None, repos: list[str] | None = None) -> list[Result]:
    """Run the selected areas and return every Result. Never raises: an unexpected error becomes NOT EXECUTED."""
    want = only or set(AREAS)
    out: list[Result] = []
    if "repos" in want:
        for p in (repos or cfg["repos"]):
            try:
                out.append(one_repo(p, cfg["timeouts_s"]["git"]))
            except Exception as e:  # noqa: BLE001 - a check must not abort the sweep
                out.append(ne("repos", p, f"unexpected {type(e).__name__}: {e}"))
    if "host" in want:
        try:
            out.append(host_check(cfg["host_limits"], cfg["timeouts_s"]["host"]))
        except Exception as e:  # noqa: BLE001
            out.append(ne("host", "pressure", f"unexpected {type(e).__name__}: {e}"))
    if not out:
        out.append(ne("sweep", "any check", "no repos configured and no area selected"))
    return out


def exit_code(results: list[Result]) -> int:
    """1 if any FAIL, else 3 if any check did not run, else 0."""
    if any(r.result == FAIL for r in results):
        return 1
    return 3 if any(r.result == NE for r in results) else 0


def verdict(results: list[Result]) -> str:
    """CLOSED, CLOSED WITH WARNINGS, NOT CLOSED or UNKNOWN."""
    code = exit_code(results)
    if code == 1:
        return "NOT CLOSED (a check failed)"
    if code == 3:
        return "UNKNOWN (a check could not run, so it is not proven closed)"
    return "CLOSED WITH WARNINGS" if any(r.result == WARN for r in results) else "CLOSED"


def render(results: list[Result]) -> str:
    """Format Results as a table with a numbered first column, a tally, the verdict and proposed actions."""
    cut = lambda s, n: s if len(s) <= n else s[: n - 1] + "~"  # noqa: E731
    rows = [("#", "area", "check", "result", "evidence", "proposed action")]
    for i, r in enumerate(results, 1):
        rows.append((str(i), r.area, cut(r.check, 26), r.result, cut(r.evidence, 70), r.action_id or ("see below" if r.action else "")))
    w = [max(len(x[c]) for x in rows) for c in range(6)]
    lines = ["  ".join(x[c].ljust(w[c]) for c in range(6)).rstrip() for x in rows]
    lines += ["", "  ".join(f"{k}={sum(r.result == k for r in results)}" for k in (PASS, WARN, FAIL, NE)),
              f"VERDICT: {verdict(results)}"]
    acts = [(i, r) for i, r in enumerate(results, 1) if r.action]
    if acts:
        lines += ["", "Proposed actions (nothing was run; each needs your yes):"]
        lines += [f"  {i}. {r.action}" for i, r in acts]
    return "\n".join(lines)


def apply(wanted: list[str], cfg: dict) -> int:
    """Run named action ids from cfg["apply"] only. Needs a real terminal and a typed yes per action."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()) or any(os.environ.get(k) for k in HEADLESS_ENV):
        print("refused: --apply needs an interactive terminal (no headless, cron or piped runs)", file=sys.stderr)
        return 2
    allowed = cfg["apply"]
    if not wanted or any(w not in allowed for w in wanted):
        print(f"refused: name explicit ids from {sorted(allowed) or 'an empty list (config apply is empty)'}", file=sys.stderr)
        return 2
    plan = []
    for w in wanted:
        cmd = allowed[w]
        try:
            argv = shlex.split(cmd)
        except ValueError:
            print(f"refused: {w}: cannot parse the configured command", file=sys.stderr)
            return 2
        why = refusal(argv, apply=True)
        if why:   # every id is checked before anything is asked or run
            print(f"refused: {w}: `{cmd}` is {why}", file=sys.stderr)
            return 2
        plan.append((w, cmd, argv))
    for w, cmd, argv in plan:
        if input(f"{w}: run `{cmd}` ? type yes: ").strip() != "yes":
            print(f"{w}: skipped")
            continue
        p = run(argv, 900, apply=True)
        print(f"{w}: {p.status} rc={p.rc}\n{(p.out or p.err)[-400:]}")
    print("Now re-run the sweep to confirm the new state.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    ap = argparse.ArgumentParser(description="Week-close sweep (read-only; actions are proposed, never run)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--only", help="comma list of areas: " + ",".join(AREAS))
    ap.add_argument("--config", help="path to a sweep.json (default config/sweep.json)")
    ap.add_argument("--repo", action="append", help="check this repo path instead of the configured list (repeatable)")
    ap.add_argument("--apply", help="comma list of action ids from config 'apply'")
    a = ap.parse_args(argv)
    try:
        cfg = load_config(Path(a.config) if a.config else None)
    except ValueError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 3
    if a.apply:
        return apply([x.strip() for x in a.apply.split(",") if x.strip()], cfg)
    only = set(x.strip() for x in a.only.split(",")) if a.only else None
    if only and not only <= set(AREAS):
        ap.error(f"--only must be from {list(AREAS)}")
    results = collect(cfg, only, a.repo)
    if a.json:
        print(json.dumps({"exit": exit_code(results), "verdict": verdict(results),
                          "results": [asdict(r) for r in results]}, indent=1))
    else:
        print(render(results))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())

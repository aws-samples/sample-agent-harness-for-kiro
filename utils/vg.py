#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Slim verification-gate runner: built, tested, wired, documented, committed, pushed.

    python3 utils/vg.py [--repo DIR] [--mode light|full] [--files A B ...] [--config PATH] [--json]

Gates run in the order given by config/vg.json. Each returns one Result: ok, fail or not-executed.
A gate that did not run, had nothing to look at, or could not get an answer (a missing tool, a timeout,
no remote, an exception) is not-executed, never ok. `light` looks at changed files only (uncommitted
files plus the files of the unpushed commits, or HEAD's commit when there is no upstream; `--files`
overrides); `full` looks at every tracked or untracked-but-not-ignored file. Gates:
  built       files exist, .py files compile, .json files parse
  tested      every code file in code_dirs has a test file (test_pattern) and those tests pass (python3 -m pytest)
  wired       utils/orphan_detector.py finds no public symbol without a caller
  documented  code files have a module docstring and their directory has a README.md, and utils/headercheck.py
              finds no violation (--- metadata block in each file, front matter and a section in each README).
              When the repo has a brain/ folder or config/frontmatter_gate.json, utils/frontmatter_gate.py also
              runs: any violation fails, and "nothing to check" makes the gate not-executed
  committed   no file in scope is modified, staged or untracked
  pushed      HEAD is on the remote tip of the current branch
Exit 0 every gate ok, 1 any gate failed, 2 bad config, 3 nothing failed but a gate did not run.
Subprocesses use the literal programs git and python3 with list-form arguments, no shell.

---
type: code
kind: cli
purpose: Run a short ordered list of verification gates over changed or all files and report ok, fail or not-executed
status: active
date: 2026-12-10
pii: none
tags: [scope/utils, topic/verification, topic/fail-loud]
called_by: [smoke.py, tests/test_vg.py]
---
Called by: smoke.py (vg check), tests/test_vg.py
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
CONFIG = KIT / "config" / "vg.json"
ORPHAN = Path(__file__).resolve().parent / "orphan_detector.py"
HEADERCHECK = Path(__file__).resolve().parent / "headercheck.py"
FRONTMATTER = Path(__file__).resolve().parent / "frontmatter_gate.py"
OK, FAIL, NE = "ok", "fail", "not-executed"
DEFAULTS = {"gates": ["built", "tested", "wired", "documented", "committed", "pushed"], "code_dirs": ["utils", "hooks"],
            "test_pattern": "tests/test_{stem}.py", "doc_name": "README.md",
            "timeouts_s": {"git": 30, "tests": 300, "wired": 60}}


@dataclass
class Result:
    """One gate's verdict. status is ok, fail or not-executed."""
    gate: str
    status: str
    detail: str


class ConfigError(ValueError):
    """config/vg.json is unreadable or has the wrong shape."""


def load_config(path: Path | None = None) -> dict:
    """Config merged over defaults. Raises ConfigError, so a broken file never runs a quiet default.

    Called by: main, tests/test_vg.py.
    """
    path = Path(path) if path else CONFIG
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read {path.name}: {exc}") from exc
    if not isinstance(raw, dict) or not isinstance(raw.get("gates", []), list):
        raise ConfigError("config must be an object with a gates list")
    cfg = {**DEFAULTS, **raw}
    cfg["timeouts_s"] = {**DEFAULTS["timeouts_s"], **(raw.get("timeouts_s") or {})}
    if not isinstance(cfg["code_dirs"], list) or "{stem}" not in str(cfg["test_pattern"]):
        raise ConfigError("code_dirs must be a list and test_pattern must contain {stem}")
    return cfg


def _done(r: "subprocess.CompletedProcess | None") -> tuple[int | None, str]:
    """(returncode, combined output); (None, "") when the program was missing or timed out. Called by: git, py."""
    if r is None:
        return None, ""
    return r.returncode, (r.stdout + r.stderr).strip()


def git(repo: Path, timeout: int, *args: str) -> tuple[int | None, str]:
    """Run git with a literal program name and list argv, no shell. Called by: scope_files and the gates."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], cwd=repo, capture_output=True, text=True,
                           timeout=timeout, stdin=subprocess.DEVNULL, env=env)
    except (subprocess.TimeoutExpired, OSError):
        r = None
    return _done(r)


def _py_args_ok(args: tuple[str, ...]) -> bool:
    """Exact allowlist for py(): pytest on named files, the packaged orphan detector, headercheck or frontmatter_gate. Called by: py."""
    pytest = ("-m", "pytest", "-q", "-p", "no:cacheprovider")
    if args[:5] == pytest and len(args) > 5:
        return all(a and not a.startswith("-") for a in args[5:])
    if len(args) >= 4 and args[0] == str(HEADERCHECK) and args[1] == "check" and args[2] == "--root":
        return all(a and not a.startswith("-") for a in args[3:])
    if len(args) == 4 and args[0] == str(FRONTMATTER) and args[1] == "check" and args[2] == "--root":
        return bool(args[3]) and not args[3].startswith("-")
    return len(args) >= 3 and args[0] == str(ORPHAN) and args[1] == "--root" and not args[2].startswith("-")


def py(repo: Path, timeout: int, *args: str) -> tuple[int | None, str]:
    """Run python3 on an allowlisted shape only (_py_args_ok). `env --` just starts the literal python3.

    Called by: gate_tested, gate_wired, gate_documented.
    """
    if not _py_args_ok(args):
        return None, ""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")   # a gate must not dirty the tree it checks
    try:
        r = subprocess.run(["env", "--", "python3", *args], cwd=repo, capture_output=True, text=True,
                           timeout=timeout, stdin=subprocess.DEVNULL, env=env)
    except (subprocess.TimeoutExpired, OSError):
        r = None
    return _done(r)


def scope_files(repo: Path, mode: str, explicit: list[str] | None, cfg: dict) -> list[str] | None:
    """Files the gates look at, or None when git cannot say. Called by: run_gates."""
    t = cfg["timeouts_s"]["git"]
    if explicit:
        return [f for f in explicit if f]
    if mode == "full":
        rc, out = git(repo, t, "ls-files", "-co", "--exclude-standard")
        return out.splitlines() if rc == 0 else None
    rc, status = git(repo, t, "status", "--porcelain", "-uall")
    if rc != 0:
        return None
    files = {line[3:].split(" -> ")[-1].strip('"') for line in status.splitlines() if len(line) > 3}
    rc, up = git(repo, t, "rev-parse", "--verify", "-q", "@{upstream}")
    rng = ["diff", "--name-only", "@{upstream}..HEAD"] if rc == 0 else ["show", "--name-only", "--pretty=", "HEAD"]
    rc, out = git(repo, t, *rng)
    if rc == 0:
        files.update(out.splitlines())
    return sorted(f for f in files if f)


def _code(files: list[str], cfg: dict) -> list[str]:
    return [f for f in files if f.endswith(".py") and f.split("/")[0] in cfg["code_dirs"] and "/" in f]


def gate_built(repo, files, cfg, mode):
    """Files exist, .py compile, .json parse. Called by: run_gates."""
    checked, bad = 0, []
    for f in files:
        p = repo / f
        if not (f.endswith(".py") or f.endswith(".json")):
            continue
        if not p.is_file():
            bad.append(f"{f} missing")
            continue
        checked += 1
        try:
            text = p.read_text(encoding="utf-8")
            compile(text, f, "exec") if f.endswith(".py") else json.loads(text)
        except (SyntaxError, ValueError, OSError) as exc:
            bad.append(f"{f}: {type(exc).__name__}")
    if bad:
        return Result("built", FAIL, "; ".join(bad[:5]))
    return Result("built", OK, f"{checked} files") if checked else Result("built", NE, "no .py or .json files in scope")


def gate_tested(repo, files, cfg, mode):
    """Each code file has a test and the tests pass. Called by: run_gates."""
    code = _code(files, cfg)
    if not code:
        return Result("tested", NE, "no code files in scope")
    tests, absent = [], []
    for f in code:
        t = cfg["test_pattern"].format(stem=Path(f).stem)
        (tests if (repo / t).is_file() else absent).append(t if (repo / t).is_file() else f)
    if absent:
        return Result("tested", FAIL, "no test file for " + ", ".join(absent[:5]))
    rc, out = py(repo, cfg["timeouts_s"]["tests"], "-m", "pytest", "-q", "-p", "no:cacheprovider", *sorted(set(tests)))
    if rc is None or "No module named pytest" in out:
        return Result("tested", NE, "pytest did not run")
    return Result("tested", OK, f"{len(set(tests))} test files pass") if rc == 0 else Result("tested", FAIL, out.splitlines()[-1][:160] if out else "tests failed")


def gate_wired(repo, files, cfg, mode):
    """utils/orphan_detector.py finds no unwired public symbol. Called by: run_gates."""
    if not ORPHAN.is_file():
        return Result("wired", NE, "orphan_detector.py not found")
    utils = [f for f in _code(files, cfg) if f.startswith("utils/")]
    if not utils:
        return Result("wired", NE, "no utils files in scope")
    rc, out = py(repo, cfg["timeouts_s"]["wired"], str(ORPHAN), "--root", str(repo), *utils)
    if rc is None:
        return Result("wired", NE, "orphan_detector did not run")
    if rc == 0:
        return Result("wired", OK, f"{len(utils)} files, no orphans")
    return Result("wired", FAIL, "orphans: " + "; ".join(out.splitlines()[1:4])) if rc == 1 else Result("wired", NE, f"orphan_detector exit {rc}")


def gate_documented(repo, files, cfg, mode):
    """Module docstring plus a README.md beside each code file. Called by: run_gates."""
    code = _code(files, cfg)
    if not code:
        return Result("documented", NE, "no code files in scope")
    bad = []
    for f in code:
        try:
            doc = ast.get_docstring(ast.parse((repo / f).read_text(encoding="utf-8")))
        except (SyntaxError, OSError):
            return Result("documented", NE, f"cannot read {f}")
        if not doc:
            bad.append(f"{f} has no docstring")
        if not (repo / Path(f).parent / cfg["doc_name"]).is_file():
            bad.append(f"{Path(f).parent}/ has no {cfg['doc_name']}")
    if bad:
        return Result("documented", FAIL, "; ".join(sorted(set(bad))[:5]))
    rc, out = py(repo, cfg["timeouts_s"]["wired"], str(HEADERCHECK), "check", "--root", str(repo), *code)
    if rc is None:
        return Result("documented", NE, "headercheck did not run")
    if rc == 1:
        return Result("documented", FAIL, "headercheck: " + "; ".join(out.splitlines()[:3]))
    if rc != 0:
        return Result("documented", NE, f"headercheck exit {rc}")
    if not ((repo / "brain").is_dir() or (repo / "config" / "frontmatter_gate.json").is_file()):
        return Result("documented", OK, f"{len(code)} files, headercheck clean")
    rc, out = py(repo, cfg["timeouts_s"]["wired"], str(FRONTMATTER), "check", "--root", str(repo))
    if rc is None:
        return Result("documented", NE, "frontmatter_gate did not run")
    if rc == 0:
        return Result("documented", OK, f"{len(code)} files, headercheck and frontmatter clean")
    if rc == 1:
        return Result("documented", FAIL, "frontmatter: " + "; ".join(out.splitlines()[:3]))
    return Result("documented", NE, f"frontmatter_gate exit {rc}")


def gate_committed(repo, files, cfg, mode):
    """No modified, staged or untracked file. Called by: run_gates."""
    rc, out = git(repo, cfg["timeouts_s"]["git"], "status", "--porcelain", "-uall")
    if rc != 0:
        return Result("committed", NE, "git status did not answer")
    dirty = [line[3:] for line in out.splitlines() if len(line) > 3]
    return Result("committed", FAIL, f"{len(dirty)} uncommitted: " + ", ".join(dirty[:5])) if dirty else Result("committed", OK, "tree clean")


def gate_pushed(repo, files, cfg, mode):
    """HEAD is the tip of, or inside, the current branch on a remote. Called by: run_gates."""
    t = cfg["timeouts_s"]["git"]
    rc, remotes = git(repo, t, "remote")
    if rc != 0 or not remotes.split():
        return Result("pushed", NE, "no remote configured")
    rc, branch = git(repo, t, "rev-parse", "--abbrev-ref", "HEAD")
    rc2, head = git(repo, t, "rev-parse", "HEAD")
    if rc != 0 or rc2 != 0 or branch == "HEAD":
        return Result("pushed", NE, "no branch or commit to check")
    answered = False
    for remote in remotes.split():
        rc, out = git(repo, t, "ls-remote", remote, f"refs/heads/{branch}")
        if rc != 0:
            continue
        answered = True
        tip = out.split()[0] if out else ""
        if tip == head or (tip and git(repo, t, "merge-base", "--is-ancestor", head, tip)[0] == 0):
            return Result("pushed", OK, f"{branch} on {remote}")
    return Result("pushed", FAIL, f"HEAD is not on {branch} of any remote") if answered else Result("pushed", NE, "no remote answered")


GATES = {"built": gate_built, "tested": gate_tested, "wired": gate_wired, "documented": gate_documented,
         "committed": gate_committed, "pushed": gate_pushed}


def run_gates(repo: Path, mode: str = "light", explicit: list[str] | None = None, cfg: dict | None = None) -> list[Result]:
    """Run the configured gates in order. A gate that raises is not-executed. Called by: main, tests/test_vg.py."""
    cfg, repo = cfg or load_config(), Path(repo).resolve()
    files = scope_files(repo, mode, explicit, cfg)
    results = []
    for name in cfg["gates"]:
        fn = GATES.get(name)
        if fn is None:
            results.append(Result(str(name), NE, "unknown gate"))
        elif files is None:
            results.append(Result(name, NE, "git could not list the files in scope"))
        else:
            try:
                results.append(fn(repo, files, cfg, mode))
            except Exception as exc:  # a crashed gate did not run
                results.append(Result(name, NE, f"{type(exc).__name__}: {str(exc)[:120]}"))
    return results


def exit_code(results: list[Result]) -> int:
    """1 when any gate failed, 3 when none failed but one did not run, else 0. Called by: main."""
    if any(r.status == FAIL for r in results):
        return 1
    return 3 if any(r.status != OK for r in results) or not results else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Slim verification-gate runner")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--mode", choices=("light", "full"), default="light")
    ap.add_argument("--files", nargs="*")
    ap.add_argument("--config")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        cfg = load_config(Path(a.config) if a.config else None)
    except ConfigError as exc:
        print(f"vg: {exc}", file=sys.stderr)
        return 2
    results = run_gates(Path(a.repo), a.mode, a.files, cfg)
    if a.json:
        print(json.dumps([asdict(r) for r in results], indent=2))
    else:
        for r in results:
            print(f"{r.status:13} {r.gate:11} {r.detail}")
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())

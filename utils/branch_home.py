#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Branch home: bring work done on a remote host home as a reviewed merge request, then deploy the merge back safely.

    branch_home.py plan <remote-branch>
    branch_home.py land <remote-branch> --title T [--tests auto|f1,f2] [--allow-protected] [--merge]
    branch_home.py deploy <merge-sha> [--dry-run]
Exit 0 ok; 2 bad arguments, or protected paths need an explicit allow, or --merge with no forge adapter;
3 merge conflict; 4 tests failed (or could not run); 5 git, ssh or forge error.

plan   fetches the remote branch into <ref_namespace><branch>, prints ahead/behind against main_ref, the changed files,
       and a FLAG line for each file that matches protected_paths.
land   makes a worktree from that ref, merges main_ref into it (stop on conflict, worktree kept), runs tests (auto = the
       tests/test_<name>.py of each changed utils or hooks file, else test_cmd in full with a log), pushes a feature
       branch `home/<branch>`, opens the merge request through the forge adapter and prints its id and head sha. Flagged
       files block unless --allow-protected. --merge merges only with the head sha pinned and reads the state back as
       merged; with adapter `none` it is refused before anything happens.
deploy lists the files the merge changed (<sha>^1..<sha>). For each file it compares the blob id the remote copy has now
       with the blob id at <sha>^1 (NEW when absent). Only when they are equal (or the remote copy is absent for a NEW
       file) does it run `git checkout <main_ref> -- <files>` on the remote. SKIP files are never touched. The remote part
       is one script through utils/remote_run.py with `set -euo pipefail`: all verdicts are computed first (reads only),
       then one checkout writes the OK files, so a failure writes nothing. --dry-run runs the reads only.
The tool never pushes the main branch, never force-pushes and never merges unless asked with --merge. Names are checked
(branch ^[A-Za-z0-9._/-]{1,80}$, sha hex, title printable and short) and every command is a list-form argv; git and ssh go
through utils/argv_guard.py, the forge program (glab or gh) is one literal spawn each.
Config: config/branch_home.json (HARNESS_CONFIG_DIR overrides the directory); the operator may replace the forge commands.
Called by: tests/test_branch_home.py. Stdlib only.

---
type: code
kind: cli
purpose: Plan, land as a merge request, and safely deploy back remote branch work
status: active
pii: none
tags: [scope/utils, topic/remote, topic/git]
called_by: [tests/test_branch_home.py]
---
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402
import remote_run  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]{1,80}$")
SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
FILE_RE = re.compile(r"^[A-Za-z0-9_./@+-]{1,300}$")
ALIAS_RE = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")
PATH_RE = re.compile(r"^/[A-Za-z0-9_./@+-]{1,300}$")
NS_RE = re.compile(r"^refs/[A-Za-z0-9._/-]{1,60}/$")
MAIN_RE = re.compile(r"^[A-Za-z0-9._-]{1,40}/[A-Za-z0-9._/-]{1,60}$")
GIT_TIMEOUT = 120

DEFAULT_FORGE = {
    "gitlab-cli": {
        "open": ["glab", "mr", "create", "--source-branch", "{branch}", "--target-branch", "{target}",
                 "--title", "{title}", "--description", "{title}", "--yes"],
        "merge": ["glab", "mr", "merge", "{id}", "--sha", "{sha}", "--yes"],
        "state": ["glab", "mr", "view", "{id}"]},
    "github-cli": {
        "open": ["gh", "pr", "create", "--head", "{branch}", "--base", "{target}", "--title", "{title}",
                 "--body", "{title}"],
        "merge": ["gh", "pr", "merge", "{id}", "--match-head-commit", "{sha}", "--merge"],
        "state": ["gh", "pr", "view", "{id}", "--json", "state", "--jq", ".state"]},
}
_DEFAULT = {"remote": "remote-host", "remote_repo": "/srv/agent/repo", "remote_url": "", "main_ref": "origin/main",
            "protected_paths": [], "forge_adapter": "none", "forge_commands": {}, "test_cmd": [],
            "ref_namespace": "refs/remotes/home/", "push_remote": "origin", "repo": "", "worktree_root": "",
            "test_timeout_s": 900}


class Fail(Exception):
    """A step failed; .code is the exit code."""

    def __init__(self, code: int, msg: str):
        super().__init__(msg)
        self.code = code


def config() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "branch_home.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


# ----------------------------------------------------------------------------- validation
def check_branch(b: str) -> str:
    if (not isinstance(b, str) or not BRANCH_RE.match(b) or b.startswith(("-", "/")) or b.endswith(("/", ".lock"))
            or ".." in b or "//" in b or "@{" in b):
        raise Fail(2, f"bad branch name {b!r}: use [A-Za-z0-9._/-], 1-80 characters")
    return b


def check_sha(s: str) -> str:
    if not isinstance(s, str) or not SHA_RE.match(s):
        raise Fail(2, f"bad sha {s!r}")
    return s


def check_title(t: str) -> str:
    if not isinstance(t, str) or not t.strip() or len(t) > 120 or not t.isprintable() or t.startswith("-"):
        raise Fail(2, "bad title: printable text, 1-120 characters, not starting with '-'")
    return t


def check_cfg(cfg: dict) -> None:
    if not MAIN_RE.match(str(cfg["main_ref"])) or ".." in str(cfg["main_ref"]):
        raise Fail(2, f"bad main_ref {cfg['main_ref']!r}")
    if not ALIAS_RE.match(str(cfg["remote"])) or str(cfg["remote"]).startswith("-"):
        raise Fail(2, "bad remote alias")
    if not NS_RE.match(str(cfg["ref_namespace"])):
        raise Fail(2, "bad ref_namespace")
    if not PATH_RE.match(str(cfg["remote_repo"])):
        raise Fail(2, "bad remote_repo")
    if cfg["forge_adapter"] not in ("none", "gitlab-cli", "github-cli"):
        raise Fail(2, f"unknown forge_adapter {cfg['forge_adapter']!r}")


def protected(cfg: dict, path: str) -> bool:
    return any(fnmatch.fnmatch(path, str(g)) or path.startswith(str(g).rstrip("*/") + "/") and str(g).endswith("*")
               for g in cfg.get("protected_paths") or [])


# ----------------------------------------------------------------------------- runners
def _git(repo: str | Path, *args: str, timeout: float = GIT_TIMEOUT):
    try:
        return argv_guard.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise Fail(5, f"git could not run: {e.__class__.__name__}")


def _git_ok(repo, *args: str) -> str:
    r = _git(repo, *args)
    if r.returncode != 0:
        raise Fail(5, f"git {args[0]} failed: {(r.stderr or '').strip()[:300]}")
    return (r.stdout or "").strip()


def _real_forge(argv: list[str]):
    """One literal spawn per forge program. Anything else is refused."""
    if not argv or not all(isinstance(a, str) and "\x00" not in a for a in argv):
        raise PermissionError("refused: bad forge argv")
    kw = dict(capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    if argv[0] == "glab":
        return subprocess.run(["glab", *argv[1:]], **kw)
    if argv[0] == "gh":
        return subprocess.run(["gh", *argv[1:]], **kw)
    raise PermissionError(f"refused: forge program {argv[0]!r} is not glab or gh")


def _real_remote_exec(cfg: dict):
    def run(script: str) -> tuple[int, str]:
        buf: list[str] = []

        def out(s: str) -> None:
            buf.append(s)

        code = remote_run.run_script(script, str(cfg["remote"]), remote_run.config(), out=out,
                                     err=lambda s: sys.stderr.write(s))
        return code, "".join(buf)
    return run


# ----------------------------------------------------------------------------- plan
def _repo(cfg: dict) -> Path:
    return Path(cfg.get("repo") or ROOT)


def fetch_branch(cfg: dict, branch: str) -> str:
    """Fetch the remote branch into the namespaced ref. Returns the ref name."""
    check_branch(branch)
    ref = f"{cfg['ref_namespace']}{branch}"
    url = str(cfg.get("remote_url") or f"{cfg['remote']}:{cfg['remote_repo']}")
    if url.startswith("-"):
        raise Fail(2, "bad remote url")
    _git_ok(_repo(cfg), "fetch", "--quiet", "--", url, f"+refs/heads/{branch}:{ref}")
    return ref


def plan(cfg: dict, branch: str, out=print) -> tuple[int, list[str], list[str]]:
    check_cfg(cfg)
    ref = fetch_branch(cfg, branch)
    repo = _repo(cfg)
    behind, ahead = _git_ok(repo, "rev-list", "--left-right", "--count", f"{cfg['main_ref']}...{ref}").split()
    files = [f for f in _git_ok(repo, "diff", "--name-only", f"{cfg['main_ref']}...{ref}").splitlines() if f]
    flags = [f for f in files if protected(cfg, f)]
    out(f"branch {branch}: ahead {ahead}, behind {behind} versus {cfg['main_ref']}")
    for f in files:
        out(f"  changed {f}")
    for f in flags:
        out(f"FLAG protected path: {f}")
    return 0, files, flags


# ----------------------------------------------------------------------------- land
def _target(cfg: dict) -> str:
    return str(cfg["main_ref"]).split("/", 1)[1]


def _fill(pattern: list[str], **vals: str) -> list[str]:
    out = []
    for t in pattern:
        for k, v in vals.items():
            t = t.replace("{" + k + "}", v)
        out.append(t)
    return out


def _forge_cmds(cfg: dict) -> dict:
    base = json.loads(json.dumps(DEFAULT_FORGE.get(cfg["forge_adapter"], {})))
    base.update({k: v for k, v in (cfg.get("forge_commands") or {}).items() if isinstance(v, list)})
    return base


def _related_tests(wt: Path, files: list[str]) -> list[str]:
    found = []
    for f in files:
        p = Path(f)
        if p.suffix == ".py" and p.parts and p.parts[0] in ("utils", "hooks", "scripts") and p.name != "__init__.py":
            cand = f"tests/test_{p.stem}.py"
            if (wt / cand).is_file() and cand not in found:
                found.append(cand)
        elif p.parts and p.parts[0] == "tests" and p.suffix == ".py" and (wt / f).is_file() and f not in found:
            found.append(f)
    return found


def _run_tests(cfg: dict, wt: Path, mode: str, files: list[str], log: Path, out) -> None:
    cmd = [str(c) for c in cfg.get("test_cmd") or []]
    if not cmd:
        raise Fail(4, "no test_cmd configured: tests could not run (fail closed)")
    if mode == "auto":
        extra = _related_tests(wt, files)
    else:
        extra = []
        for f in mode.split(","):
            f = f.strip()
            if not FILE_RE.match(f) or f.startswith(("/", "-")) or ".." in f.split("/") or not (wt / f).is_file():
                raise Fail(2, f"bad test file {f!r}")
            extra.append(f)
    out(f"tests: {' '.join(extra) if extra else 'full command'} (log {log})")
    try:
        with open(log, "w", encoding="utf-8") as fh:
            r = argv_guard.run([*cmd, *extra], timeout=float(cfg.get("test_timeout_s", 900)), cwd=str(wt),
                               stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        raise Fail(4, f"tests timed out; see {log}")
    except (OSError, PermissionError) as e:
        raise Fail(4, f"tests could not start: {e.__class__.__name__}: {e}")
    if r.returncode != 0:
        raise Fail(4, f"tests failed (exit {r.returncode}); see {log}")


def _parse_id(text: str) -> str | None:
    for line in reversed([ln for ln in (text or "").splitlines() if ln.strip()][-5:]):
        m = re.search(r"(?:/|!|#)(\d{1,9})\s*$", line.strip())
        if m:
            return m.group(1)
    return None


def land(cfg: dict, branch: str, title: str, tests: str = "auto", allow_protected: bool = False, merge: bool = False,
         forge_run=None, out=print) -> int:
    check_cfg(cfg)
    check_branch(branch)
    check_title(title)
    if merge and cfg["forge_adapter"] == "none":
        raise Fail(2, "--merge refused: forge_adapter is none, this tool never merges without a forge adapter")
    forge_run = forge_run or _real_forge
    _, files, flags = plan(cfg, branch, out)
    if flags and not allow_protected:
        raise Fail(2, f"{len(flags)} protected path(s) changed; rerun with --allow-protected after a human yes")
    repo = _repo(cfg)
    ref = f"{cfg['ref_namespace']}{branch}"
    feature = f"home/{branch}"
    check_branch(feature)
    if feature.split("/", 1)[1] == _target(cfg) or feature in ("home/main", "home/master"):
        raise Fail(2, "refusing a feature branch named like the main branch")
    root = Path(cfg.get("worktree_root") or ROOT / ".harness" / "branch_home")
    root.mkdir(parents=True, exist_ok=True)
    wt = Path(tempfile.mkdtemp(prefix="wt-", dir=root)) / "tree"
    _git_ok(repo, "worktree", "add", "-b", feature, str(wt), ref)
    log = wt.parent / "tests.log"
    keep = False
    try:
        m = _git(wt, "merge", "--no-edit", str(cfg["main_ref"]))
        if m.returncode != 0:
            conflicted = _git(wt, "diff", "--name-only", "--diff-filter=U").stdout.split()
            keep = True
            if conflicted:
                raise Fail(3, f"merge conflict in {', '.join(conflicted[:10])}; worktree kept at {wt}")
            raise Fail(5, f"merge failed: {(m.stderr or '').strip()[:300]}; worktree kept at {wt}")
        merged_files = [f for f in _git_ok(wt, "diff", "--name-only", f"{cfg['main_ref']}...HEAD").splitlines() if f]
        try:
            _run_tests(cfg, wt, tests, merged_files or files, log, out)
        except Fail:
            keep = True
            raise
        head = _git_ok(wt, "rev-parse", "HEAD")
        p = _git(wt, "push", str(cfg["push_remote"]), f"{feature}:refs/heads/{feature}")
        if p.returncode != 0:
            raise Fail(5, f"push failed: {(p.stderr or '').strip()[:300]}")
        out(f"pushed {feature} at {head}")
        mr = _open_request(cfg, feature, title, head, forge_run, out)
        if merge:
            _merge_request(cfg, mr, head, forge_run, out)
        return 0
    finally:
        if not keep:
            _git(repo, "worktree", "remove", "--force", str(wt))
            shutil.rmtree(wt.parent, ignore_errors=True)


def _open_request(cfg, feature, title, head, forge_run, out) -> str | None:
    if cfg["forge_adapter"] == "none":
        out(f"forge adapter none: branch pushed; open the merge request by hand. head {head}")
        return None
    cmds = _forge_cmds(cfg)
    argv = _fill(cmds["open"], branch=feature, target=_target(cfg), title=title)
    try:
        r = forge_run(argv)
    except (OSError, PermissionError, subprocess.SubprocessError) as e:
        raise Fail(5, f"forge could not run: {e.__class__.__name__}")
    if r.returncode != 0:
        raise Fail(5, f"forge refused the merge request: {(r.stderr or r.stdout or '').strip()[:300]}")
    mid = _parse_id((r.stdout or "") + "\n" + (r.stderr or ""))
    if not mid:
        raise Fail(5, "could not read the merge request id from the forge output")
    out(f"merge request {mid} head {head}")
    return mid


def _merge_request(cfg, mid, head, forge_run, out) -> None:
    if not mid or not mid.isdigit():
        raise Fail(5, "no merge request id to merge")
    cmds = _forge_cmds(cfg)
    r = forge_run(_fill(cmds["merge"], id=mid, sha=head))
    if r.returncode != 0:
        raise Fail(5, f"forge refused the merge: {(r.stderr or r.stdout or '').strip()[:300]}")
    s = forge_run(_fill(cmds["state"], id=mid))
    if s.returncode != 0 or not re.search(r"\bmerged\b", (s.stdout or ""), re.I):
        raise Fail(5, f"merge request {mid} is not reported as merged after the merge call")
    out(f"merge request {mid} merged (read back)")


# ----------------------------------------------------------------------------- deploy
def _sh(s: str) -> str:
    return shlex.quote(s)


def deploy_verdicts(cfg: dict, sha: str) -> tuple[list[tuple[str, str, str]], list[tuple[str, str]]]:
    """Return (checks, local_skips). checks: (path, old blob id or NEW, new blob id). local_skips: (path, reason)."""
    repo = _repo(cfg)
    _git_ok(repo, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")
    p = _git(repo, "rev-parse", "--verify", "--quiet", f"{sha}^1")
    if p.returncode != 0:
        raise Fail(2, f"{sha} has no first parent: not a merge or commit on a branch")
    rows = _git_ok(repo, "diff", "--name-status", "--no-renames", "-z", f"{sha}^1", sha).split("\0")
    checks, skips = [], []
    i = 0
    while i + 1 < len(rows):
        status, path = rows[i], rows[i + 1]
        i += 2
        if not FILE_RE.match(path) or path.startswith(("/", "-")) or ".." in path.split("/"):
            skips.append((path.replace("\n", "?")[:80], "unsafe file name; not touched"))
            continue
        if status.startswith("D"):
            skips.append((path, "deleted by the merge; not touched"))
            continue
        old = "NEW" if status.startswith("A") else _git_ok(repo, "rev-parse", f"{sha}^1:{path}")
        new = _git_ok(repo, "rev-parse", f"{sha}:{path}")
        checks.append((path, old, new))
    return checks, skips


def deploy_script(cfg: dict, sha: str, checks: list[tuple[str, str, str]], dry: bool) -> str:
    main_ref = str(cfg["main_ref"])
    lines = ["set -euo pipefail", f"cd {_sh(str(cfg['remote_repo']))}"]
    if not dry:
        lines += [f"git fetch --quiet -- {_sh(main_ref.split('/', 1)[0])}",
                  f"git rev-parse --verify --quiet {_sh(main_ref + '^{commit}')} >/dev/null || "
                  f"{{ echo 'ERR {main_ref} is missing on the remote' >&2; exit 5; }}",
                  f"git merge-base --is-ancestor {_sh(sha)} {_sh(main_ref)} || "
                  f"{{ echo 'ERR {sha} is not in {main_ref} on the remote' >&2; exit 5; }}"]
    else:
        lines.append(f"git rev-parse --git-dir >/dev/null")
    lines.append("ok=()")
    for path, old, new in checks:
        q = _sh(path)
        lines += [
            f"f={q}; old={_sh(old)}; new={_sh(new)}",
            'if [ -L "$f" ] || { [ -e "$f" ] && [ ! -f "$f" ]; }; then',
            '  echo "SKIP $f not a plain file on the remote"',
            'else',
            '  if [ -f "$f" ]; then cur=$(git hash-object -- "$f"); else cur=ABSENT; fi',
            '  if [ "$cur" = "$new" ]; then echo "OK $f already current"',
            '  elif [ "$old" = NEW ] && [ "$cur" = ABSENT ]; then echo "OK $f new file, absent on the remote"; ok+=("$f")',
            '  elif [ "$old" = NEW ]; then echo "SKIP $f exists on the remote but is new in the merge"',
            '  elif [ "$cur" = ABSENT ]; then echo "SKIP $f was removed on the remote"',
            '  elif [ "$cur" = "$old" ]; then echo "OK $f remote copy equals the old version"; ok+=("$f")',
            '  else echo "SKIP $f edited on the remote"',
            '  fi',
            'fi']
    if dry:
        lines.append('echo "DRY-RUN: ${#ok[@]} file(s) would be updated; nothing written"')
    else:
        lines += ['if [ "${#ok[@]}" -gt 0 ]; then',
                  f'  git checkout {_sh(main_ref)} -- "${{ok[@]}}"',
                  '  echo "UPDATED ${#ok[@]} file(s)"',
                  'else echo "UPDATED 0 file(s)"; fi']
    return "\n".join(lines) + "\n"


def deploy(cfg: dict, sha: str, dry_run: bool = False, remote_exec=None, out=print) -> int:
    check_cfg(cfg)
    check_sha(sha)
    checks, skips = deploy_verdicts(cfg, sha)
    for path, why in skips:
        out(f"SKIP {path} {why}")
    if not checks:
        out("nothing to deploy" if not skips else "no deployable files")
        return 0
    remote_exec = remote_exec or _real_remote_exec(cfg)
    code, text = remote_exec(deploy_script(cfg, sha, checks, dry_run))
    for ln in text.splitlines():
        out(ln)
    if code != 0:
        raise Fail(5, f"remote script failed with exit {code}; no file was written by this tool after the failure")
    return 0


# ----------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None, forge_run=None, remote_exec=None, out=print, cfg: dict | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="branch_home")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("branch")
    la = sub.add_parser("land")
    la.add_argument("branch")
    la.add_argument("--title", required=True)
    la.add_argument("--tests", default="auto")
    la.add_argument("--allow-protected", action="store_true")
    la.add_argument("--merge", action="store_true")
    d = sub.add_parser("deploy")
    d.add_argument("sha")
    d.add_argument("--dry-run", action="store_true")
    try:
        a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        return 2 if e.code else 0
    cfg = cfg or config()
    try:
        if a.cmd == "plan":
            return plan(cfg, a.branch, out)[0]
        if a.cmd == "land":
            return land(cfg, a.branch, a.title, a.tests, a.allow_protected, a.merge, forge_run, out)
        return deploy(cfg, a.sha, a.dry_run, remote_exec, out)
    except Fail as e:
        print(f"branch_home: {e}", file=sys.stderr)
        return e.code
    except (OSError, PermissionError, subprocess.SubprocessError) as e:
        print(f"branch_home: {e.__class__.__name__}: {e}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())

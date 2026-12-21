#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Pull work: bring a remote clone's work back as ONE patch against a shared base commit.

A remote clone cannot push, so its work (commits plus uncommitted changes plus new files) is
exported as a single patch relative to a base commit that both sides have, then applied onto a
new branch in the receiving clone.

Usage (run inside the clone you are working on):
  python3 utils/pull_work.py status [--base REV]
  python3 utils/pull_work.py show   [--base REV]
  python3 utils/pull_work.py patch --out FILE [--base REV]    # temp index; work tree and real index untouched
  python3 utils/pull_work.py apply FILE --branch NAME         # in the receiving clone; refuses a dirty tree
  python3 utils/pull_work.py commits --from DIR --branch NAME [--ref REF] [--upstream REV]
                                                              # cherry-pick DIR's commits that upstream lacks
Secret paths never travel: `patch`, `apply` and `commits` refuse a change that touches secrets/*, .env*,
*.pem, *.key or .git/* (any depth, any case; adds, modifications, deletions and BOTH sides of a rename or
copy) and name the paths. The check reads the patch the way git does (git apply --numstat), not by guessing.
`commits` fetches DIR (a local directory only, never a URL or a transport command), asks `git cherry`
which of its commits upstream does not already hold by patch-id, and cherry-picks those, oldest first,
onto a new branch built in a throwaway worktree (removed afterwards; the branch stays). It refuses a
dirty receiving tree and, on a conflict, leaves no branch behind.
Base defaults to the merge-base with the upstream branch (or --base). The patch starts with
"# pull-work" comment lines (base sha and original commit subjects); git apply ignores them.
Git is called list-form, no shell. Stdlib only.
Called by: docs (orchestration section), tests/test_orchestration.py

---
type: code
kind: cli
purpose: Bring a remote clone's work back as one patch against a shared base commit
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]{1,80}$")


class PullError(Exception):
    pass


# Paths that must never travel between machines. Matched on the lower-cased path, `*` also crosses `/`.
DENY = ("secrets/*", "*/secrets/*", ".env*", "*/.env*", "*.pem", "*.key", ".git/*", "*/.git/*")


READ_ONLY = {"status", "diff", "log", "rev-parse", "merge-base"}


def git(*args: str, env: dict | None = None, check: bool = True) -> str:
    if args and args[0] in READ_ONLY:  # do not refresh the index or race index.lock
        env = dict(os.environ if env is None else env, GIT_OPTIONAL_LOCKS="0")
    r = subprocess.run(["git", *args], capture_output=True, text=True, env=env)
    if check and r.returncode != 0:
        raise PullError(f"git {' '.join(args[:2])} failed: {r.stderr.strip()}")
    return r.stdout


def base_of(base: str | None) -> str:
    if base:
        return git("rev-parse", "--verify", f"{base}^{{commit}}").strip()
    r = subprocess.run(["git", "merge-base", "HEAD", "@{upstream}"], capture_output=True, text=True,
                       env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
    if r.returncode != 0:
        raise PullError("no upstream to find a base; pass --base <commit>")
    return r.stdout.strip()


def is_dirty() -> bool:
    return bool(git("status", "--porcelain").strip())


def subjects(base: str) -> list[str]:
    return [s for s in git("log", "--reverse", "--format=%s", f"{base}..HEAD").splitlines() if s]


def make_patch(base: str) -> str:
    """Diff of (HEAD + all work-tree changes + untracked, minus ignored) against base, via a temp index."""
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(td) / "index"))
        git("read-tree", "HEAD", env=env)
        git("add", "-A", env=env)
        tree = git("write-tree", env=env).strip()
    diff = git("diff", "--binary", "--full-index", base, tree)
    head = [f"# pull-work base {base}"] + [f"# pull-work commit {s}" for s in subjects(base)]
    return "\n".join(head) + "\n" + diff


def denied(paths) -> list[str]:
    """The paths that match DENY, sorted and de-duplicated."""
    return sorted({p for p in paths if any(fnmatch.fnmatchcase(p.lower(), d) for d in DENY)})


def patch_paths(text: str) -> set[str]:
    """Every path a patch touches, as git reads it: `git apply --numstat -z` (adds, edits, deletes, the new
    side of a rename) plus the `rename/copy from|to` lines (the old side, which numstat omits). Fails
    closed: a patch git cannot parse raises PullError. A patch with no file sections has no paths."""
    if not re.search(r"^(diff --git |--- |\+\+\+ )", text, re.M):
        return set()
    r = subprocess.run(["git", "apply", "--numstat", "-z"], input=text, capture_output=True, text=True)
    if r.returncode != 0:
        raise PullError(f"cannot read the patch, refusing it: {r.stderr.strip()[:200]}")
    paths: set[str] = set()
    parts = r.stdout.split("\0")
    i = 0
    while i < len(parts):
        m = re.fullmatch(r"(\d+|-)\t(\d+|-)\t(.*)", parts[i], re.S)
        i += 1
        if m and m.group(3):
            paths.add(m.group(3))
        elif m:  # rename form: the two paths follow as their own fields
            paths.update(x for x in parts[i:i + 2] if x)
            i += 2
    for m in re.finditer(r"^(?:rename|copy) (?:from|to) (.+)$", text, re.M):
        paths.add(m.group(1).strip().strip('"'))
    return paths


def refuse_denied(paths) -> None:
    bad = denied(paths)
    if bad:
        raise PullError("refusing secret paths, nothing was written or applied: " + ", ".join(bad[:10])
                        + (f" (+{len(bad) - 10} more)" if len(bad) > 10 else ""))


def cmd_status(a) -> int:
    base = base_of(a.base)
    n = len(subjects(base))
    print(f"base: {base}\nhead: {git('rev-parse', 'HEAD').strip()}\ncommits ahead: {n}\n"
          f"dirty: {'yes' if is_dirty() else 'no'}")
    return 0


def cmd_show(a) -> int:
    base = base_of(a.base)
    print(git("log", "--reverse", "--format=%h %s", f"{base}..HEAD"), end="")
    print(git("diff", "--stat", base, "--"), end="")
    return 0


def cmd_patch(a) -> int:
    patch = make_patch(base_of(a.base))
    refuse_denied(patch_paths(patch))
    Path(a.out).write_text(patch)
    print(f"wrote {a.out} ({len(patch)} bytes)")
    return 0


def cmd_apply(a) -> int:
    if not BRANCH_RE.match(a.branch) or a.branch.startswith("-"):
        raise PullError(f"bad branch name: {a.branch!r}")
    text = Path(a.file).read_text(errors="replace")
    m = re.search(r"^# pull-work base ([0-9a-f]{40})$", text, re.M)
    if not m:
        raise PullError("not a pull-work patch (no base line)")
    msgs = re.findall(r"^# pull-work commit (.+)$", text, re.M)
    refuse_denied(patch_paths(text))
    if is_dirty():
        raise PullError("working tree is dirty; commit or stash first")
    if subprocess.run(["git", "merge-base", "--is-ancestor", m.group(1), "HEAD"]).returncode != 0:
        raise PullError("base commit is not an ancestor of HEAD here; fetch first")
    prev = git("rev-parse", "--abbrev-ref", "HEAD").strip()
    if prev == "HEAD":
        prev = git("rev-parse", "HEAD").strip()  # detached: go back to the commit
    git("checkout", "-b", a.branch)
    try:
        git("apply", "--index", "--whitespace=nowarn", str(Path(a.file).resolve()))
        body = "Applied from a pull-work patch. Original commits:\n" + "\n".join(f"- {s}" for s in msgs)
        git("commit", "-m", msgs[0] if len(msgs) == 1 else "Remote work (pull-work patch)", "-m", body)
        git("checkout", "-q", prev)  # go back: the patch lives only on its branch until someone checks it out
    except PullError:
        git("reset", "-q", "--hard", "HEAD", check=False)  # restore index and tree to the old tip
        git("checkout", "-q", prev, check=False)
        git("branch", "-D", a.branch, check=False)
        raise
    print(f"applied on branch {a.branch}; you are back on {prev if len(prev) != 40 else prev[:10]}. Read the diff (git diff {prev if len(prev) != 40 else prev[:10]}..{a.branch}) before you check it out or merge it")
    return 0


def cmd_commits(a) -> int:
    if not BRANCH_RE.match(a.branch) or a.branch.startswith("-"):
        raise PullError(f"bad branch name: {a.branch!r}")
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,80}", a.ref) or a.ref.startswith("-"):
        raise PullError(f"bad ref: {a.ref!r}")
    src = Path(a.src)
    if not src.is_dir():
        raise PullError("--from must be a local directory holding a git clone")
    if is_dirty():
        raise PullError("working tree is dirty; commit or stash first")
    if subprocess.run(["git", "rev-parse", "--verify", "-q", f"refs/heads/{a.branch}"], capture_output=True).returncode == 0:
        raise PullError(f"branch {a.branch} already exists")
    up = git("rev-parse", "--verify", f"{a.upstream}^{{commit}}").strip()
    env = dict(os.environ, GIT_ALLOW_PROTOCOL="file")
    git("fetch", "--quiet", "--no-tags", "--", str(src.resolve()), a.ref, env=env)
    tip = git("rev-parse", "FETCH_HEAD").strip()
    picks, skipped = [], []
    for ln in git("cherry", up, tip).splitlines():
        mark, sha = ln.split()[:2]
        (picks if mark == "+" else skipped).append(sha)
    for sha in skipped:
        print(f"{sha[:10]} skipped: upstream already has it by patch-id")
    if not picks:
        print("nothing to pick")
        return 0
    for sha in picks:  # the deny list is checked on every commit before anything is created
        refuse_denied(git("diff-tree", "--no-commit-id", "--name-only", "-r", "--no-renames", "-z", "--root", "-m", sha).split("\0"))
    wt = tempfile.mkdtemp(prefix="pull-work-")
    made = False
    try:
        git("worktree", "add", "-q", "-b", a.branch, wt, up)
        made = True
        for sha in picks:
            r = subprocess.run(["git", "-C", wt, "cherry-pick", "-x", sha], capture_output=True, text=True)
            if r.returncode != 0:
                raise PullError(f"{sha[:10]} does not apply cleanly: {(r.stdout + r.stderr).strip()[-300:]}")
            print(f"{sha[:10]} picked: {git('log', '-1', '--format=%s', sha).strip()}")
    except PullError:
        if made:
            subprocess.run(["git", "-C", wt, "cherry-pick", "--abort"], capture_output=True)
        git("worktree", "remove", "--force", wt, check=False)
        git("branch", "-D", a.branch, check=False)
        raise
    finally:
        git("worktree", "remove", "--force", wt, check=False)
        if Path(wt).exists():
            try:
                os.rmdir(wt)
            except OSError:
                pass
    print(f"picked {len(picks)} commit(s) onto branch {a.branch}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="return remote work as one patch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("status", "show", "patch"):
        p = sub.add_parser(n); p.add_argument("--base")
        if n == "patch":
            p.add_argument("--out", required=True)
    p = sub.add_parser("apply"); p.add_argument("file"); p.add_argument("--branch", required=True)
    p = sub.add_parser("commits")
    p.add_argument("--from", dest="src", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--ref", default="HEAD")
    p.add_argument("--upstream", default="@{upstream}")
    a = ap.parse_args(argv)
    try:
        return {"status": cmd_status, "show": cmd_show, "patch": cmd_patch, "apply": cmd_apply, "commits": cmd_commits}[a.cmd](a)
    except (PullError, OSError) as e:
        print(f"pull_work: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

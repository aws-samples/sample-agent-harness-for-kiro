#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""commit_paths: commit ONLY the named paths, through a temporary git index.

Why: in a tree shared by several agent sessions a plain `git commit` commits whatever another
session staged. This builds a throwaway index (GIT_INDEX_FILE) from HEAD plus exactly the named
paths, commits that, then resets only those paths in the real index. Files another session staged
are not committed and stay staged. The normal git hooks run (the pre-commit scan sees the temporary
index).

KNOWN LIMIT: it commits the working-tree content of each named file, as `git commit -- <path>`
does. If another session has edited the SAME file, those edits go with your commit. Name only files
that are wholly yours; dirty_gate.py (recorded writes) covers the rest.

Refuses: a gitignored path, a path with no change, a path outside the repo, an empty result, and a
repo with no commits yet. If HEAD moves while the tree is built it rebuilds (three tries) and never
commits a stale tree on a new parent. A move in the instant between that check and `git commit`
cannot be excluded; the commit is then inspected and a warning printed.

Usage:  python3 utils/commit_paths.py [--dry-run] -m "message" <path> [<path> ...]

---
type: code
kind: cli
purpose: Commit only named paths via a temporary index so another session's staged files cannot ride along
status: active
pii: none
tags: [scope/utils, topic/git]
---
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TRIES = 3


def git(root: Path, *args: str, env: Optional[Dict[str, str]] = None, check: bool = True) -> str:
    """Run git in root and return stdout; raise RuntimeError on failure when check is true."""
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()}")
    return r.stdout


def repo_root(start: Optional[Path] = None) -> Path:
    """Top level of the work tree containing start (default: the current directory)."""
    r = subprocess.run(["git", "-C", str(start or Path.cwd()), "rev-parse", "--show-toplevel"],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("not inside a git work tree")
    return Path(r.stdout.strip())


def normalize(root: Path, paths: List[str], base: Optional[Path] = None) -> List[str]:
    """Repo-relative POSIX paths from relative (to base, default cwd) or absolute input."""
    base = base or Path.cwd()
    out = []
    for p in paths:
        ap = Path(p) if os.path.isabs(p) else base / p
        try:
            out.append(ap.resolve(strict=False).relative_to(root.resolve()).as_posix())
        except ValueError:
            raise RuntimeError(f"outside the repo: {p}") from None
    return out


def validate(root: Path, rels: List[str]) -> None:
    """Refuse gitignored (untracked) paths and paths with no change."""
    for rel in rels:
        tracked = bool(git(root, "ls-files", "--", rel).strip())
        ignored = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", rel]).returncode == 0
        if not tracked and ignored:
            raise RuntimeError(f"gitignored, refusing: {rel}")
        if not git(root, "status", "--porcelain", "--untracked-files=all", "--", rel).strip():
            raise RuntimeError(f"not changed, refusing: {rel}")


def temp_index_tree(root: Path, rels: List[str], tmp: str) -> Tuple[Dict[str, str], str]:
    """Build a temporary index = HEAD + rels. Returns (env for git, tree sha)."""
    env = {"GIT_INDEX_FILE": os.path.join(tmp, "index")}
    git(root, "read-tree", "HEAD", env=env)
    git(root, "add", "-A", "--", *rels, env=env)
    return env, git(root, "write-tree", env=env).strip()


def _head(root: Path) -> str:
    r = git(root, "rev-parse", "--verify", "-q", "HEAD", check=False).strip()
    if not r:
        raise RuntimeError("repository has no commits yet; make the first commit with plain git")
    return r


def commit(root: Path, rels: List[str], message: str, dry_run: bool = False) -> str:
    """Commit exactly rels. Returns the new short sha, or a dry-run summary."""
    for attempt in range(TRIES):
        try:
            return _commit_once(root, rels, message, dry_run)
        except _HeadMoved:
            if attempt == TRIES - 1:
                raise RuntimeError("HEAD kept moving; gave up after %d tries, nothing committed" % TRIES)
    raise RuntimeError("unreachable")


class _HeadMoved(Exception):
    pass


def _commit_once(root: Path, rels: List[str], message: str, dry_run: bool) -> str:
    validate(root, rels)
    base = _head(root)
    tmp = tempfile.mkdtemp(prefix="commit-paths-")
    try:
        env, tree = temp_index_tree(root, rels, tmp)
        staged = git(root, "diff", "--cached", "--name-only", env=env).split("\n")
        staged = [s for s in staged if s]
        if tree == git(root, "rev-parse", "HEAD^{tree}").strip():
            raise RuntimeError("nothing to commit: the named paths equal HEAD")
        if dry_run:
            return "dry-run, would commit: " + ", ".join(staged)
        if _head(root) != base:  # a stale tree on a new parent would revert their commit
            raise _HeadMoved()
        git(root, "commit", "-q", "-m", message, env=env)
        new = git(root, "rev-parse", "--short", "HEAD").strip()
        if git(root, "rev-parse", "HEAD^").strip() != base:
            print("WARNING: HEAD moved while committing; inspect `git show --stat HEAD`", file=sys.stderr)
        extra = set(git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").split()) - set(staged)
        if extra:
            print(f"WARNING: commit has unexpected paths: {sorted(extra)}", file=sys.stderr)
        git(root, "reset", "-q", "HEAD", "--", *rels, check=False)  # real index: only the named paths
        return new
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="commit_paths", description="Commit only the named paths.")
    ap.add_argument("-m", "--message", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    try:
        root = repo_root()
        print(commit(root, normalize(root, a.paths), a.message, a.dry_run))
    except RuntimeError as exc:
        print(f"commit_paths: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

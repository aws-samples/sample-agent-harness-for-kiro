#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""dirty_gate: which tracked files did THIS session leave uncommitted, and park them safely.

A PostToolUse hook (hooks/write_record.py) appends every tracked file a session writes with a
file-edit tool to <logs>/session-writes/<session>.jsonl. Only that record blocks `end`. Edits made
through the shell are not recorded, so `end` also lists the other dirty tracked files as "possibly
yours" without blocking.

Commands (session id: --session ID, else $HARNESS_SESSION_ID, else $KIRO_SESSION_ID):
  list                 every dirty tracked file with its basis (recorded or other) and parked state
  end                  exit 1 while a recorded file is neither committed nor parked;
                       exit 2 when no session id is available (a gate must not pass blind)
  park --name N paths  commit the paths to branch park/N through a temporary index; the work tree
                       and the real index are untouched. Never stashes, never pushes.

Override the end gate with HARNESS_DIRTY_OK=1 (say so in your summary).

---
type: code
kind: cli
purpose: Per-session record of written tracked files, an end-of-session gate and park-to-branch
status: active
pii: none
tags: [scope/utils, topic/git]
called_by: [utils/compact_gate.py, hooks/write_record.py]
---
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Set

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils.commit_paths import git, normalize, repo_root, temp_index_tree, validate  # noqa: E402

_SAFE = re.compile(r"[^A-Za-z0-9_.-]")


def session_id(explicit: str = "") -> str:
    return explicit or os.environ.get("HARNESS_SESSION_ID") or os.environ.get("KIRO_SESSION_ID") or ""


def records_dir(root: Path) -> Path:
    base = os.environ.get("HARNESS_LOG_DIR")
    return (Path(base) if base else root / "logs") / "session-writes"


def writes_file(root: Path, sid: str) -> Path:
    """Record path for a session; the id is reduced to a safe file name."""
    return records_dir(root) / (_SAFE.sub("_", sid)[:100] + ".jsonl")


def dirty_tracked(root: Path) -> List[str]:
    """Modified, deleted or staged TRACKED paths."""
    out = git(root, "status", "--porcelain", "-z", "--untracked-files=no").split("\0")
    paths = set()
    i = 0
    while i < len(out):
        e = out[i]
        if len(e) > 3:
            paths.add(e[3:])
            if e[0] in "RC":  # rename/copy entries carry the origin path as the next field
                i += 1
        i += 1
    return sorted(paths)


def recorded(root: Path, sid: str) -> Set[str]:
    f = writes_file(root, sid)
    out: Set[str] = set()
    if not sid or not f.exists():
        return out
    for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            out.add(str(json.loads(ln)["path"]))
        except (ValueError, KeyError, TypeError):
            continue
    return out


def parked_on(root: Path, rel: str) -> str:
    """A park/* branch holding the file's exact current content (or its deletion), else ''."""
    refs = git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads/park").split()
    f = root / rel
    if not f.exists():  # a deletion is parked when the branch no longer has the path
        for r in refs:
            if subprocess.run(["git", "-C", str(root), "cat-file", "-e", f"{r}:{rel}"],
                              capture_output=True).returncode != 0:
                return r
        return ""
    blob = git(root, "hash-object", "--", rel).strip()
    for r in refs:
        if git(root, "rev-parse", f"{r}:{rel}", check=False).strip() == blob:
            return r
    return ""


def classify(root: Path, sid: str) -> List[Dict[str, str]]:
    rec = recorded(root, sid)
    return [{"path": p, "basis": "recorded" if p in rec else "other", "parked": parked_on(root, p)}
            for p in dirty_tracked(root)]


def cmd_end(root: Path, sid: str) -> int:
    if not sid:
        print("dirty_gate: no session id (pass --session or set HARNESS_SESSION_ID); "
              "cannot tell which files are yours", file=sys.stderr)
        return 2
    rows = classify(root, sid)
    mine = [r for r in rows if r["basis"] == "recorded"]
    other = [r for r in rows if r["basis"] == "other"]
    for r in mine:
        print(f"{('PARKED ' + r['parked']) if r['parked'] else 'UNCOMMITTED':<30} {r['path']}")
    if other:
        print(f"\nPossibly yours, NOT blocking (no write record; shell-driven edits are not recorded): {len(other)}")
        for r in other:
            print(f"  ? {r['path']}")
    open_ = [r for r in mine if not r["parked"]]
    if open_ and os.environ.get("HARNESS_DIRTY_OK") != "1":
        print(f"\nREFUSE: {len(open_)} tracked file(s) written by this session are uncommitted. "
              "Commit with `python3 utils/commit_paths.py -m MSG <paths>` or park with "
              "`python3 utils/dirty_gate.py park --name N <paths>`. Do not stash.")
        return 1
    return 0


_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$")


def cmd_park(root: Path, name: str, paths: List[str]) -> int:
    if not _NAME.match(name) or ".." in name or name.endswith(".lock"):
        raise RuntimeError(f"bad park name: {name!r}")
    rels = normalize(root, paths)
    validate(root, rels)
    ref = f"park/{name}"
    tmp = tempfile.mkdtemp(prefix="park-")
    try:
        env, tree = temp_index_tree(root, rels, tmp)
        old = git(root, "rev-parse", "--verify", "-q", f"refs/heads/{ref}", check=False).strip()
        parent = old or git(root, "rev-parse", "HEAD").strip()
        sha = git(root, "commit-tree", tree, "-p", parent, "-m", f"park: {name}\n\n" + "\n".join(rels)).strip()
        git(root, "update-ref", f"refs/heads/{ref}", sha, old or "")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"parked {len(rels)} path(s) on {ref} ({sha[:8]}); work tree untouched, not pushed")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    sess = ""
    if "--session" in argv:
        i = argv.index("--session")
        sess = argv[i + 1] if i + 1 < len(argv) else ""
        del argv[i:i + 2]
    try:
        root = repo_root()
        cmd = argv[0] if argv else "list"
        sid = session_id(sess)
        if cmd == "end":
            return cmd_end(root, sid)
        if cmd == "park":
            i = argv.index("--name")
            name = argv[i + 1]
            return cmd_park(root, name, [a for k, a in enumerate(argv[1:], 1) if k not in (i, i + 1)])
        if cmd == "list":
            for r in classify(root, sid):
                print(f"{r['basis']:<9} {('parked:' + r['parked']) if r['parked'] else '':<24} {r['path']}")
            return 0
        print(f"dirty_gate: unknown command {cmd!r}", file=sys.stderr)
        return 2
    except (RuntimeError, ValueError, IndexError) as exc:
        print(f"dirty_gate: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

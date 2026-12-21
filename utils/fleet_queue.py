#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Fleet plan storage: plans, inbox files and reply files for utils/fleet.py.

Layout (under $FLEET_DIR, default ./fleet):
  <plan-id>/plan.json         {id, text, created, targets: {name: state}}
  <plan-id>/inbox-<t>.md      the message (mode 0600), written only on --go
  <plan-id>/reply-<t>.md      written by the target agent
gc(days) prunes old plans (see its docstring for what it never touches).
States: planned, pending (busy, waiting for flush), ringing (doorbell typed or possibly typed; never retyped),
delivered, not-started, cancelled, expired.
Stdlib only.
Called by: utils/fleet.py

---
type: code
kind: lib
purpose: Storage for fleet plans, inbox files and reply files used by utils/fleet.py
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/lib]
---
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re
import secrets
import time
from pathlib import Path

NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")
PLAN_RE = re.compile(r"^p-[0-9a-f]{8}$")


def root() -> Path:
    return Path(os.environ.get("FLEET_DIR", "fleet")).resolve()


def valid_target(name: str) -> bool:
    return bool(NAME_RE.fullmatch(name)) and name not in (".", "..")


def plan_dir(plan_id: str) -> Path:
    if not isinstance(plan_id, str) or not PLAN_RE.fullmatch(plan_id):
        raise ValueError(f"bad plan id: {plan_id!r}")
    return root() / plan_id


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def text_ok(plan: dict) -> bool:
    """True when the stored text still matches the hash made at planning time."""
    return plan.get("sha256") == text_hash(str(plan.get("text", "")))


@contextlib.contextmanager
def lock(plan_id: str):
    """Exclusive per-plan lock (flock on <plan>/plan.lock). Serialises deliver, flush and cancel."""
    d = plan_dir(plan_id)
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(d / "plan.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)  # closing releases the flock


def new_plan(text: str, targets: list[str]) -> dict:
    plan = {"id": "p-" + secrets.token_hex(4), "text": text, "sha256": text_hash(text), "created": int(time.time()),
            "targets": {t: "planned" for t in targets}}
    save(plan)
    return plan


def save(plan: dict) -> None:
    """Write plan.json 0600 (it holds the message text) under a 0700 state root and plan dir."""
    d = plan_dir(plan["id"])
    root().mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(root(), 0o700)
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(d, 0o700)
    tmp = d / "plan.json.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(json.dumps(plan, indent=2))
    os.chmod(tmp, 0o600)
    os.replace(tmp, d / "plan.json")


def load(plan_id: str) -> dict:
    p = plan_dir(plan_id) / "plan.json"
    if not p.is_file():
        raise FileNotFoundError(f"no such plan: {plan_id}")
    return json.loads(p.read_text())


def all_plans() -> list[dict]:
    out = []
    if root().is_dir():
        for d in sorted(root().iterdir()):
            if PLAN_RE.fullmatch(d.name) and (d / "plan.json").is_file():
                out.append(json.loads((d / "plan.json").read_text()))
    return out


def inbox_path(plan_id: str, target: str) -> Path:
    if not valid_target(target):
        raise ValueError(f"bad target: {target!r}")
    return plan_dir(plan_id) / f"inbox-{target}.md"


def reply_path(plan_id: str, target: str) -> Path:
    return plan_dir(plan_id) / f"reply-{target}.md"


def write_inbox(plan: dict, target: str) -> Path:
    path = inbox_path(plan["id"], target)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    body = (f"# Message for {target} (plan {plan['id']})\n\n{plan['text']}\n\n"
            f"When done, write your answer to {reply_path(plan['id'], target)}\n")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"refusing to write through {path.name}: not a regular file")
        path.unlink()  # a leftover from a failed earlier ring: replace it
        fd = os.open(path, flags, 0o600)
    except OSError as e:  # ELOOP when a symlink sits there
        raise ValueError(f"refusing to write {path.name}: {e.strerror}")
    with os.fdopen(fd, "w") as fh:
        fh.write(body)
    return path


def first_reply_line(plan_id: str, target: str) -> str:
    p = reply_path(plan_id, target)
    if not p.is_file():
        return ""
    for line in p.read_text(errors="replace").splitlines():
        if line.strip():
            return line.strip()[:80]
    return ""


def _remove_tree(d: Path) -> list[str]:
    """Delete a plan directory without following links: symlinks are unlinked, never entered. Returns the removed paths."""
    gone = []
    for dirpath, dirnames, filenames in os.walk(d, topdown=False, followlinks=False):
        for n in filenames + [x for x in dirnames if (Path(dirpath) / x).is_symlink()]:
            f = Path(dirpath) / n
            f.unlink()
            gone.append(str(f.relative_to(root())))
        if not Path(dirpath).is_symlink():
            try:
                os.rmdir(dirpath)
            except OSError:
                pass
    return gone


def gc(days: int = 7, now: float | None = None, dry_run: bool = False) -> tuple[list[str], list[str]]:
    """Prune plans, inbox files and reply files older than `days`. Returns (removed, kept) path lists.

    A plan is old when its recorded `created` time is. Never removed: a plan with a target still
    "planned" or "pending" (its inbox may be unread), a plan whose plan.json cannot be read (cannot
    prove it is not pending), and anything that is not a plan directory. Inside a plan that is kept for
    being young, inbox and reply files whose own mtime is older than `days` are removed. Takes the
    per-plan lock, so it cannot race a deliver, flush or cancel. Links are unlinked, never followed."""
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise ValueError("--days must be a whole number >= 1")
    now = time.time() if now is None else now
    cut = now - days * 86400
    removed: list[str] = []
    kept: list[str] = []
    if not root().is_dir():
        return removed, kept
    for d in sorted(root().iterdir()):
        if not PLAN_RE.fullmatch(d.name) or d.is_symlink() or not d.is_dir():
            continue
        with lock(d.name):
            try:
                plan = json.loads((d / "plan.json").read_text())
                created, states = float(plan["created"]), set(plan["targets"].values())
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                kept.append(f"{d.name} (plan.json unreadable)")
                continue
            if states & {"planned", "pending"}:
                kept.append(f"{d.name} (still pending)")
                continue
            if created < cut:
                removed.extend(sorted(str(f.relative_to(root())) for f in d.rglob("*") if not f.is_dir()) if dry_run else _remove_tree(d))
                continue
            for f in sorted(d.glob("inbox-*.md")) + sorted(d.glob("reply-*.md")):
                if not f.is_symlink() and not f.is_file():
                    continue
                if f.lstat().st_mtime < cut:
                    if not dry_run:
                        f.unlink()
                    removed.append(str(f.relative_to(root())))
    return removed, kept

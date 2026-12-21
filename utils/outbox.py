#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Draft outbox: queue a send, approve it once, consume it once.

  enqueue(root, tool, tool_input) -> id      store the exact call (.harness/outbox/<id>.json)
  approve(root, id, who, ttl_seconds=900)    single-use approval bound to the call hash
  consume(root, id, tool, tool_input) -> (tool, input)
                                             tool and tool_input are REQUIRED: the call you are
                                             about to make. Refused unless it matches both the
                                             approval hash and the stored input; also refuses
                                             expired, reused or tampered approvals. Exclusive:
                                             of two concurrent consumes only one wins (flock).
  An item takes ONE approval ever (consumed or not); a new approval needs a new enqueue.
  Receipts go to logs/outbox-receipts.jsonl: event, id, hash prefix, who, char count. No text.

CLI:  python3 utils/outbox.py enqueue TOOL JSON | list | approve ID WHO [TTL] | consume ID TOOL JSON | receipts
Called by: this CLI and any sender that wants a queue between "drafted" and "sent". It reuses
hooks/lib/approval.call_hash, so the hash equals the one the outbound gate computes.
Honest limits: an approval binds a CALL, not a person. "who" is a label the caller types (the
OS user is recorded next to it); nothing proves it. The store is a plain writable directory
(files 0600, dir 0700) with no HMAC or signature, so anything running as you can edit or approve
it. It is a speed bump against mistakes, not a boundary (an agent with a shell can run it).
Stdlib only.

---
type: code
kind: lib
purpose: Draft outbox: queue a send, approve it once, consume it once
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/lib]
---
"""
from __future__ import annotations

import fcntl
import getpass
import json
import math
import os
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks" / "lib"))
import approval  # noqa: E402
import event as ev  # noqa: E402


MAX_TTL = 86400


class OutboxError(Exception):
    pass


def _dir(root) -> Path:
    return Path(root) / ".harness" / "outbox"


def _path(root, oid: str) -> Path:
    if not oid.isalnum():
        raise OutboxError("bad outbox id")
    return _dir(root) / f"{oid}.json"


def _load(root, oid: str) -> dict:
    try:
        return json.loads(_path(root, oid).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OutboxError(f"unknown or unreadable outbox item {oid}") from exc


def _save(root, oid: str, item: dict) -> None:
    p = _path(root, oid)
    p.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(p.parent, 0o700)
    tmp = p.with_name(p.name + f".{uuid.uuid4().hex}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(item))
    os.replace(tmp, p)


@contextmanager
def _lock(root, oid: str):
    """Exclusive per-item lock (flock on <id>.lock); held across read-check-write."""
    d = _dir(root)
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    _path(root, oid)  # validates the id
    fd = ev.lock_file(root, f"{oid}.lock")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)  # closing releases the lock


def _receipt(root, event: str, oid: str, item: dict, who: str = "") -> None:
    chars = len(json.dumps(item.get("input", {}), default=str))
    row = {"ts": time.time(), "event": event, "id": oid, "hash": item["hash"][:16],
           "tool": item["tool"], "who": who, "input_chars": chars}
    d = Path(root) / "logs"
    d.mkdir(parents=True, exist_ok=True)
    with ev.open_private_append(d / "outbox-receipts.jsonl") as fh:
        fh.write(json.dumps(row) + "\n")


def enqueue(root, tool: str, tool_input: dict) -> str:
    oid = uuid.uuid4().hex[:12]
    item = {"tool": tool, "input": tool_input, "hash": approval.call_hash(tool, tool_input),
            "created": time.time(), "approval": None}
    _save(root, oid, item)
    _receipt(root, "enqueued", oid, item)
    return oid


def list_items(root) -> list:
    out = []
    for p in sorted(_dir(root).glob("*.json")) if _dir(root).is_dir() else []:
        try:
            it = json.loads(p.read_text(encoding="utf-8"))
            ap = it.get("approval") or {}
            state = "used" if ap.get("used") else "approved" if ap else "pending"
            out.append({"id": p.stem, "tool": it["tool"], "state": state, "hash": it["hash"][:12]})
        except (OSError, ValueError, KeyError):
            out.append({"id": p.stem, "tool": "?", "state": "corrupt", "hash": ""})
    return out


def _ttl(ttl_seconds) -> float:
    try:
        ttl = float(ttl_seconds)
    except (TypeError, ValueError) as exc:
        raise OutboxError("ttl must be a number") from exc
    if not math.isfinite(ttl) or not 0 < ttl <= MAX_TTL:
        raise OutboxError(f"ttl must be a finite number of seconds, 0 < ttl <= {MAX_TTL}")
    return ttl


def approve(root, oid: str, who: str, ttl_seconds: float = 900) -> dict:
    ttl = _ttl(ttl_seconds)
    if not who or not str(who).strip():
        raise OutboxError("approve needs a name")
    with _lock(root, oid):
        item = _load(root, oid)
        if item.get("approval") is not None:
            raise OutboxError("already approved (an item takes one approval; enqueue again)")
        if approval.call_hash(item["tool"], item["input"]) != item["hash"]:
            raise OutboxError("stored call does not match its hash (tampered)")
        now = time.time()
        try:
            os_user = getpass.getuser()
        except Exception:  # noqa: BLE001
            os_user = ""
        # who is an unverified label; os_user and ts are recorded beside it, none is proof.
        item["approval"] = {"who": str(who), "os_user": os_user, "ts": now, "expires": now + ttl,
                            "hash": item["hash"], "used": False}
        _save(root, oid, item)
        _receipt(root, "approved", oid, item, str(who))
        return item["approval"]


def consume(root, oid: str, tool: str, tool_input: dict):
    """Claim the approval for exactly the call (tool, tool_input) you are about to make."""
    if not isinstance(tool, str) or not isinstance(tool_input, dict):
        raise OutboxError("consume needs the tool name and tool_input of the call being made")
    with _lock(root, oid):
        item = _load(root, oid)
        ap = item.get("approval")
        if not ap:
            raise OutboxError("not approved")
        if ap.get("used"):
            raise OutboxError("approval already used")
        if not time.time() <= float(ap["expires"]):
            raise OutboxError("approval expired")
        h = approval.call_hash(item["tool"], item["input"])
        if h != ap["hash"] or h != item["hash"]:
            raise OutboxError("call changed since approval (hash mismatch)")
        if approval.call_hash(tool, tool_input) != h or tool != item["tool"] \
                or tool_input != item["input"]:
            raise OutboxError("the call being sent differs from the approved one")
        ap["used"] = True
        _save(root, oid, item)
        _receipt(root, "consumed", oid, item, ap.get("who", ""))
        return item["tool"], item["input"]


def receipts(root) -> list:
    p = Path(root) / "logs" / "outbox-receipts.jsonl"
    rows = []
    for line in (p.read_text(encoding="utf-8").splitlines() if p.exists() else []):
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    root = os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent
    try:
        if a[:1] == ["list"]:
            for it in list_items(root):
                print(f"{it['id']}  {it['state']:9} {it['tool']}  {it['hash']}")
        elif a[:1] == ["approve"] and len(a) >= 3:
            ap = approve(root, a[1], a[2], a[3] if len(a) > 3 else 900)
            print(f"approved {a[1]} by {ap['who']}, single use, until {time.ctime(ap['expires'])}")
        elif a[:1] == ["enqueue"] and len(a) == 3:
            print(enqueue(root, a[1], json.loads(a[2])))
        elif a[:1] == ["consume"] and len(a) == 4:
            tool, inp = consume(root, a[1], a[2], json.loads(a[3]))
            print(json.dumps({"tool": tool, "input": inp}))
        elif a[:1] == ["receipts"]:
            for r in receipts(root):
                print(json.dumps(r))
        else:
            print(__doc__)
            return 2
    except (OutboxError, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Delegation receipts: know which requests nobody answered.

When one session asks another to do something (say, fleet send, pair start), the sender records a
receipt on a ledger item. `needs` lists receipts past their expected time with no answer; `close`
writes a closing event once the reply file exists and has real content.

  delegations.py record --item ID --via say|fleet|pair --to NAME --reply PATH [--expect-min N]
                        --text-file F [--template-file F] [--remote]
  delegations.py needs [--now ISO]
  delegations.py close [--go]          dry run lists what would close
Exit 0 always for needs/close, 2 for a refused record, 3 on bad arguments. HARNESS_DELEGATIONS=0 turns
writing off. Receipts are ledger events (`assign`, `assign-close`); this module writes nothing else and
never deletes a reply file. Honest limit: the ledger is plain files, so another process running as you
could forge a closing line. Reply CONTENT is never read, only its size and a hash.

Config: config/delegations.json (HARNESS_CONFIG_DIR overrides the directory).
Called by: utils/say.py and utils/fleet.py (fail-soft record_receipt), utils/ledger.py (needs_lines),
tests/test_delegations.py. Stdlib only.

---
type: code
kind: cli
purpose: Record, list and close delegation receipts on ledger items
status: active
pii: none
tags: [scope/utils, topic/ledger, topic/delegation]
---
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402
import ledger  # noqa: E402

VIAS = ("say", "fleet", "pair")
_NAME = re.compile(r"^[A-Za-z0-9._-]{1,48}$")
_PATH = re.compile(r"^/[\w./-]{1,300}$")
_DEFAULT = {"default_expect_min": 30, "min_reply_bytes": 20, "remote_check_cmd": []}


def config() -> dict:
    cfg = dict(_DEFAULT)
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ledger.ROOT / "config")
    try:
        loaded = json.loads((d / "delegations.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def enabled() -> bool:
    return os.environ.get("HARNESS_DELEGATIONS", "1") != "0"


def _now(now: datetime | None = None) -> datetime:
    return now or datetime.now().astimezone()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record(item: str, via: str, to: str, reply: str, text: str, expect_min: float | None = None,
           template: str | None = None, remote: bool = False, now: datetime | None = None) -> str:
    """Append an `assign` event and return the receipt id. Raises ValueError for a refusal
    (unknown or closed item, bad names). Called by: the CLI, record_receipt."""
    if via not in VIAS:
        raise ValueError(f"--via must be one of {VIAS}")
    if not _NAME.match(to):
        raise ValueError("--to must match ^[A-Za-z0-9._-]{1,48}$")
    if not _PATH.match(reply):
        raise ValueError("reply path must be an absolute path of plain characters")
    its = ledger.items()
    if item not in its:
        raise ValueError(f"no item {item}")
    if its[item]["state"] in ledger.TERMINAL:
        raise ValueError(f"{item} is {its[item]['state']}; refusing to record a receipt")
    cfg = config()
    mins = float(cfg["default_expect_min"] if expect_min is None else expect_min)
    when = _now(now)
    rid = "r-" + secrets.token_hex(4)
    head = "".join(c for c in text if c.isprintable())[:80]
    data = {"receipt": rid, "via": via, "to": to, "reply": reply, "sha256": _sha(text.encode()), "head": head,
            "expect_by": (when + timedelta(minutes=mins)).isoformat(timespec="seconds"), "remote": bool(remote)}
    if template is not None:
        data["template_sha256"] = _sha(template.encode())
    ledger.append(item, "assign", data, actor="delegation")
    return rid


def record_receipt(item: str, via: str, to: str, reply: str, text: str, **kw) -> str | None:
    """Fail-soft wrapper for senders: a receipt error is logged to stderr and never blocks the send."""
    if not enabled():
        return None
    try:
        return record(item, via, to, reply, text, **kw)
    except (ValueError, OSError) as e:
        print(f"delegations: receipt not recorded: {e}", file=sys.stderr)
        return None


def _parse_now(text: str | None) -> datetime:
    if not text:
        return _now()
    d = datetime.fromisoformat(text)
    return d if d.tzinfo else d.astimezone()


def overdue(its: dict, now: datetime) -> list[tuple[str, dict, float]]:
    """(item id, receipt, minutes late) for open receipts past expect_by on non-terminal items."""
    out = []
    for iid, it in its.items():
        if it["state"] in ledger.TERMINAL:
            continue
        for r in it.get("receipts", []):
            if r["closed"] or not r["expect_by"]:
                continue
            try:
                late = ((now - datetime.fromisoformat(r["expect_by"])).total_seconds()) // 60
            except ValueError:
                continue
            if late > 0:
                out.append((iid, r, late))
    return sorted(out, key=lambda t: (-t[2], t[0]))


def needs_lines(its: dict, now: datetime | None = None) -> list[str]:
    """One line per overdue receipt. Called by: ledger.py `needs`."""
    if not enabled():
        return []
    return [f"{iid} unanswered to={r['to']} via={r['via']} {late:.0f} min late (receipt {r['id']})"
            for iid, r, late in overdue(its, _now(now))]


def _remote_exists(path: str, cfg: dict) -> bool | None:
    """True/False when the check ran, None when it could not run (receipt stays open)."""
    argv = cfg.get("remote_check_cmd") or []
    if not argv or not _PATH.match(path):
        return None
    try:
        r = argv_guard.run([str(x).replace("{path}", path) for x in argv],
                           capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.returncode == 0


def answered(r: dict, cfg: dict) -> bool:
    """A reply counts when the file exists, is big enough and is not the unmodified template."""
    path = r.get("reply", "")
    if r.get("remote"):
        return _remote_exists(path, cfg) is True
    p = Path(path)
    try:
        if not p.is_file() or p.stat().st_size < int(cfg["min_reply_bytes"]):
            return False
        if r.get("template_sha256") and _sha(p.read_bytes()) == r["template_sha256"]:
            return False
    except OSError:
        return False
    return True


def close(go: bool) -> list[tuple[str, str]]:
    """Close receipts whose reply now exists. Returns (item, receipt) pairs. Called by: the CLI."""
    cfg = config()
    its = ledger.items()
    found = []
    for iid, it in its.items():
        if it["state"] in ledger.TERMINAL:
            continue
        for r in it.get("receipts", []):
            if not r["closed"] and answered(r, cfg):
                found.append((iid, r["id"]))
    if go and enabled():
        for iid, rid in found:
            ledger.append(iid, "assign-close", {"receipt": rid}, actor="delegation")
    return found


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="delegations")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--item", required=True)
    r.add_argument("--via", required=True)
    r.add_argument("--to", required=True)
    r.add_argument("--reply", required=True)
    r.add_argument("--expect-min", type=float, default=None)
    r.add_argument("--text-file", required=True)
    r.add_argument("--template-file", default="")
    r.add_argument("--remote", action="store_true")
    n = sub.add_parser("needs")
    n.add_argument("--now", default="")
    c = sub.add_parser("close")
    c.add_argument("--go", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        if a.cmd == "record":
            if not enabled():
                return 0
            text = Path(a.text_file).read_text(encoding="utf-8", errors="replace")
            tpl = Path(a.template_file).read_text(encoding="utf-8", errors="replace") if a.template_file else None
            print(record(a.item, a.via, a.to, a.reply, text, a.expect_min, tpl, a.remote))
        elif a.cmd == "needs":
            print("\n".join(needs_lines(ledger.items(), _parse_now(a.now))))
        elif a.cmd == "close":
            found = close(a.go)
            verb = "closed" if a.go else "would close"
            for iid, rid in found:
                print(f"{verb} {rid} on {iid}")
    except ValueError as e:
        print(f"delegations: {e}", file=sys.stderr)
        return 2 if a.cmd == "record" else 3
    except OSError as e:
        print(f"delegations: {e}", file=sys.stderr)
        return 2 if a.cmd == "record" else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

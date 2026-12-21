#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Fleet: drive many agent TUIs running in tmux on one machine from one session.

Files plus a doorbell: the message goes into an inbox file (mode 0600) and ONE short line is
typed into the target pane (tmux send-keys -l) telling it to read the file. The message text
never goes through the keyboard. Fails closed: a pane that is not found, cannot be read, or is
not verifiably idle twice (recheck_seconds apart) is never typed into; it stays pending.

Usage (state in $FLEET_DIR, default ./fleet; config in config/fleet.json):
  python3 utils/fleet.py ls
  python3 utils/fleet.py send <name,name|all|idle> "<text>"   # DRY RUN: saves the plan only,
                                                              # writes no inbox, types nothing
  python3 utils/fleet.py send --go <plan-id> [--item ID]      # ring verified-idle targets; --item records a
                                                              # delegation receipt per delivered target (fail soft)
  python3 utils/fleet.py flush                                # retry pending targets
  python3 utils/fleet.py cancel <plan-id>
  python3 utils/fleet.py replies <plan-id>                    # target|state|first reply line
  python3 utils/fleet.py gc [--days N] [--dry-run]            # prune finished plans older than N days (default 7)
Targets are tmux session names matching ^[A-Za-z0-9._-]{1,48}$. All subprocess calls are
list-form, no shell. Stdlib only.
Reply lines are prose from another agent: `replies` passes each through utils/handoff.py, so the
target name and state must match a pattern and a list, and the text is shown labelled untrusted.
Called by: docs (orchestration section), tests/test_orchestration.py

---
type: code
kind: cli
purpose: Drive many agent TUIs running in tmux on one machine from one session
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fleet_queue as q  # noqa: E402
import handoff  # noqa: E402

CONFIG = Path(__file__).resolve().parent.parent / "config" / "fleet.json"
REPLY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["target", "state", "summary"],
                "properties": {"target": {"type": "string", "pattern": r"^[A-Za-z0-9._-]{1,48}$"},
                               "state": {"type": "string", "enum": ["planned", "pending", "ringing", "delivered", "not-started", "cancelled", "expired"]},
                               "summary": {"type": "string", "format": "freetext", "maxLength": 200}}}
_DEFAULT = {"idle_regex": r"^\s*[>❯›]\s*$", "tail_lines": 6, "ignore_prefixes": ["job-"], "recheck_seconds": 2,
            "pending_ttl_minutes": 120, "allowed_commands": ["kiro-cli", "kiro-cli-chat", "node", "bun"]}


def config() -> dict:
    cfg = dict(_DEFAULT)
    try:
        cfg.update(json.loads(CONFIG.read_text()))
    except (OSError, ValueError):
        pass
    return cfg


def _socket() -> str:
    """Optional tmux socket name (tmux -L): env FLEET_TMUX_SOCKET, else config key tmux_socket."""
    s = os.environ.get("FLEET_TMUX_SOCKET") or str(config().get("tmux_socket") or "")
    return s if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", s) else ""


def _pane(name: str) -> str:
    """Exact-match pane target. tmux 3.x needs the trailing colon: `=name` alone is "can't find pane"."""
    return f"={name}:"


def _tmux(*args: str) -> subprocess.CompletedProcess:
    sock = _socket()
    return subprocess.run(["tmux", *(["-L", sock] if sock else []), *args], capture_output=True, text=True, timeout=10)


def sessions(cfg: dict) -> list[str]:
    try:
        r = _tmux("list-sessions", "-F", "#{session_name}")
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    return [s for s in r.stdout.split() if q.valid_target(s)
            and not any(s.startswith(p) for p in cfg["ignore_prefixes"])]


def command_ok(name: str, cfg: dict) -> bool:
    """The pane's foreground process must be on the allowlist: a bare shell or REPL also shows '>'."""
    try:
        r = _tmux("display-message", "-p", "-t", _pane(name), "#{pane_current_command}")
    except (OSError, subprocess.SubprocessError):
        return False
    allowed = {str(c).lower() for c in cfg.get("allowed_commands", [])}
    return r.returncode == 0 and r.stdout.strip().lower() in allowed


def is_idle(name: str, cfg: dict) -> bool:
    """Idle = allowed foreground command and last non-empty pane line matches cfg['idle_regex']. False on any doubt."""
    if not command_ok(name, cfg):
        return False
    try:
        r = _tmux("capture-pane", "-p", "-t", _pane(name))
        if r.returncode != 0:
            return False
        lines = [x for x in r.stdout.splitlines() if x.strip()][-int(cfg["tail_lines"]):]
        return bool(lines) and re.search(cfg["idle_regex"], lines[-1]) is not None
    except (OSError, subprocess.SubprocessError, re.error, ValueError):
        return False


def verified_idle(name: str, cfg: dict) -> bool:
    if not is_idle(name, cfg):
        return False
    time.sleep(float(cfg["recheck_seconds"]))
    return is_idle(name, cfg)


def ring(plan: dict, name: str) -> str:
    """Type the one-line doorbell. The line names the inbox path, never the message.

    Returns "ok", "not-typed" (the text never reached the pane: safe to try again later) or
    "typed" (the text may be in the pane but Enter did not go through, or the call timed out:
    never type it again)."""
    line = f"Read {q.inbox_path(plan['id'], name)} and follow it."
    try:
        a = _tmux("send-keys", "-t", _pane(name), "-l", line)
    except subprocess.TimeoutExpired:
        return "typed"
    except (OSError, subprocess.SubprocessError):
        return "not-typed"
    if a.returncode != 0:
        return "not-typed"
    try:
        b = _tmux("send-keys", "-t", _pane(name), "Enter")
    except (OSError, subprocess.SubprocessError):
        return "typed"
    return "ok" if b.returncode == 0 else "typed"


def resolve_targets(spec: str, cfg: dict) -> list[str]:
    live = sessions(cfg)
    if spec == "all":
        return live
    if spec == "idle":
        return [s for s in live if is_idle(s, cfg)]
    names = [n for n in spec.split(",") if n]
    bad = [n for n in names if not q.valid_target(n)]
    if bad or not names:
        raise ValueError(f"bad target name(s): {bad or spec!r}")
    return names


def deliver(plan_id: str, cfg: dict) -> dict:
    """Ring verified-idle targets. Holds the plan lock, reloads state under it (so a cancel wins),
    and saves "ringing" BEFORE typing, so a crash can never lead to a second doorbell."""
    with q.lock(plan_id):
        plan = q.load(plan_id)
        live = set(sessions(cfg))
        ttl = float(cfg.get("pending_ttl_minutes", 120)) * 60
        stale = time.time() - float(plan.get("created", 0)) > ttl
        for name in list(plan["targets"]):
            if plan["targets"][name] not in ("planned", "pending"):
                continue
            if stale:
                plan["targets"][name] = "expired"
            elif name not in live or not command_ok(name, cfg):
                plan["targets"][name] = "not-started"
            elif verified_idle(name, cfg):
                q.write_inbox(plan, name)
                plan["targets"][name] = "ringing"
                q.save(plan)
                res = ring(plan, name)
                # "typed" = the line may already sit in the pane: stay "ringing", never retype
                plan["targets"][name] = {"ok": "delivered", "not-typed": "pending"}.get(res, "ringing")
            else:
                plan["targets"][name] = "pending"
            q.save(plan)
        return plan


def show(plan: dict) -> None:
    print(f"plan {plan['id']}")
    for name, state in plan["targets"].items():
        print(f"  {name}: {state}  doorbell: Read {q.inbox_path(plan['id'], name)} and follow it.")


def _receipts(item: str, plan: dict) -> None:
    """Record one delegation receipt per delivered target. Fail soft: never blocks or fails the send."""
    try:
        import delegations
        for name, state in plan["targets"].items():
            if state == "delivered":
                delegations.record_receipt(item, "fleet", name, str(q.reply_path(plan["id"], name)), str(plan.get("text", "")))
    except Exception as e:  # noqa: BLE001
        print(f"fleet: receipt not recorded: {e}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="drive agent sessions in tmux")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ls")
    s = sub.add_parser("send")
    s.add_argument("--go", metavar="PLAN_ID")
    s.add_argument("--item", default="", help="ledger item to hang delegation receipts on")
    s.add_argument("rest", nargs="*")
    sub.add_parser("flush")
    c = sub.add_parser("cancel"); c.add_argument("plan_id")
    r = sub.add_parser("replies"); r.add_argument("plan_id")
    g = sub.add_parser("gc")
    g.add_argument("--days", type=int, default=7)
    g.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    cfg = config()
    try:
        if a.cmd == "ls":
            for n in sessions(cfg):
                print(f"{n}\t{'idle' if is_idle(n, cfg) else 'busy'}")
        elif a.cmd == "send" and a.go:
            plan = q.load(a.go)
            if not q.text_ok(plan):
                raise ValueError(f"plan {plan['id']}: text no longer matches its recorded sha256; refusing to send")
            done = deliver(plan["id"], cfg)
            show(done)
            if a.item:
                _receipts(a.item, done)
        elif a.cmd == "send":
            if len(a.rest) != 2 or not a.rest[1].strip():
                ap.error('send needs <targets> "<text>" or --go <plan-id>')
            targets = resolve_targets(a.rest[0], cfg)
            if not targets:
                print("no targets"); return 1
            plan = q.new_plan(a.rest[1], targets)
            print("DRY RUN: nothing sent. Run: fleet.py send --go " + plan["id"])
            print(f"text (sha256 {plan['sha256'][:12]}):")
            print("".join(c for c in plan["text"] if c.isprintable() or c == "\n"))
            show(plan)
        elif a.cmd == "flush":
            for plan in q.all_plans():
                if "pending" in plan["targets"].values():
                    if not q.text_ok(plan):
                        print(f"fleet: plan {plan['id']}: text changed since planning, skipped", file=sys.stderr)
                        continue
                    show(deliver(plan["id"], cfg))
        elif a.cmd == "cancel":
            with q.lock(q.load(a.plan_id)["id"]):
                plan = q.load(a.plan_id)
                for n, st in plan["targets"].items():
                    if st in ("planned", "pending"):
                        plan["targets"][n] = "cancelled"
                q.save(plan)
            print(f"cancelled {plan['id']}")
        elif a.cmd == "gc":
            removed, kept = q.gc(a.days, dry_run=a.dry_run)
            verb = "would remove" if a.dry_run else "removed"
            for p in removed:
                print(f"{verb} {p}")
            for k in kept:
                print(f"kept {k}")
            print(f"gc: {verb} {len(removed)} file(s) older than {a.days} day(s), kept {len(kept)} plan(s) that may still be needed")
        elif a.cmd == "replies":
            plan = q.load(a.plan_id)
            print("target|state|reply")
            for n, st in plan["targets"].items():
                line = "".join(ch for ch in q.first_reply_line(plan["id"], n) if ch.isprintable())[:200]
                ok, _errs, msg = handoff.accept({"target": n, "state": st, "summary": line}, REPLY_SCHEMA)
                print(f"{n}|{st}|[untrusted] {msg['summary']['untrusted']}" if ok else f"{n}|?|REJECTED (bad target or state)")
    except (ValueError, FileNotFoundError) as e:
        print(f"fleet: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Confirm: risk class by allowlist, and a typed confirm phrase bound to the exact row.

For any UI or script that closes ledger items or runs verbs on the operator's behalf.

  confirm.py plan --verb V --row-json F    prints plan id, risk (R0-R3), effect and, for R2/R3, the phrase to type
  confirm.py go --plan ID [--phrase TEXT]  runs the registered verb. Exit 0 done; 2 refused; 4 plan expired or consumed
Library: risk_of(verb, row) -> "R0".."R3"; Plans.issue / consume / strike.

Risk: R0 read-only, R1 reversible local, R2 irreversible local, R3 irreversible remote or outbound.
For `ledger.done` the risk is R1 only when the row kind is in `safe_done_kinds`; every other or unknown
kind is R2. Keywords in the row text may only raise the risk, never lower it. A plan stores the verb, the
row id, the sha256 of the canonical row JSON, an expiry and tries left. `go` re-reads the row and refuses
if the hash changed. The phrase `confirm <verb> <row-id>` is checked exactly, on this side; a wrong phrase
costs one try and the plan is dropped after max_tries. A right phrase (or R0/R1) consumes the plan, single
use, then runs the verb's argv_template (list-form, `{id}` only from a validated id, no shell). A `go`
within min_gap_ms of the previous `go` on the same plan is ignored. Every plan, strike, refusal and run
appends one JSON line to the audit log; the phrase is never logged or echoed back on failure.
Plans are files (mode 0600, ids of 16 random hex) under CONFIRM_DIR or HARNESS_HOME/.harness/confirm.
Unknown verbs refuse. Config: config/confirm.json (HARNESS_CONFIG_DIR overrides the directory).
`go` holds an exclusive flock on <plan>.lock while it checks and consumes the plan, so two
concurrent go calls run the verb once; the second sees a consumed plan (exit 4).
Called by: tests/test_confirm.py. Stdlib only.

---
type: code
kind: cli
purpose: Classify action risk by allowlist and release high-risk verbs only after a typed phrase bound to the row hash
status: active
pii: none
tags: [scope/utils, topic/safety, topic/confirm]
---
"""
from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
RISKS = ("R0", "R1", "R2", "R3")
ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
VERB_RE = re.compile(r"^[a-z][a-z0-9_.-]{0,48}$")
PLAN_RE = re.compile(r"^[0-9a-f]{16}$")
_DEFAULT = {"verbs": {}, "safe_done_kinds": ["task", "note"], "max_tries": 3, "ttl_seconds": 300, "min_gap_ms": 400,
            "risk_keywords": {"R2": ["delete", "remove", "drop", "purge", "destroy", "reset", "overwrite", "force"],
                              "R3": ["send", "post", "publish", "deploy", "email", "push", "announce"]}}


def config() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "confirm.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def row_hash(row: dict) -> str:
    return hashlib.sha256(json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def _higher(a: str, b: str) -> str:
    return a if RISKS.index(a) >= RISKS.index(b) else b


def risk_of(verb: str, row: dict, cfg: dict | None = None) -> str:
    """Risk class. Unknown verbs raise KeyError; unknown kinds are R2; keywords only raise."""
    cfg = cfg or config()
    spec = cfg["verbs"][verb]
    base = spec.get("risk_base", "R2")
    if base not in RISKS:
        base = "R2"
    if verb == "ledger.done":
        safe = str(row.get("kind", "")) in [str(k) for k in cfg.get("safe_done_kinds", [])]
        base = _higher(base, "R1" if safe else "R2")
    text = " ".join(str(row.get(k, "")) for k in ("title", "text", "decision", "note")).lower()
    for level in ("R2", "R3"):
        for kw in cfg.get("risk_keywords", {}).get(level, []):
            if re.search(r"\b" + re.escape(str(kw).lower()), text):
                base = _higher(base, level)
    return base


def phrase_for(verb: str, row_id: str) -> str:
    return f"confirm {verb} {row_id}"


class Plans:
    """Plan files, one per plan, 0600 in a 0700 directory. `now_ms` is injectable for tests."""

    def __init__(self, d: Path | None = None, cfg: dict | None = None, now_ms=lambda: int(time.time() * 1000)):
        self.dir = Path(d or os.environ.get("CONFIRM_DIR") or ROOT / ".harness" / "confirm")
        self.cfg, self.now_ms = cfg or config(), now_ms

    def _path(self, pid: str) -> Path:
        if not PLAN_RE.match(pid or ""):
            raise ValueError("bad plan id")
        return self.dir / f"{pid}.json"

    def audit(self, event: str, **kw) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.dir, 0o700)
        rec = {"ts": self.now_ms(), "event": event, **{k: v for k, v in kw.items() if k != "phrase"}}
        fd = os.open(self.dir / "audit.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, (json.dumps(rec) + "\n").encode())
        finally:
            os.close(fd)

    def _save(self, plan: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.dir, 0o700)
        p = self._path(plan["id"])
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(json.dumps(plan))

    def load(self, pid: str) -> dict | None:
        try:
            return json.loads(self._path(pid).read_text())
        except (OSError, ValueError):
            return None

    def issue(self, verb: str, row: dict, row_path: str = "") -> dict:
        if verb not in self.cfg["verbs"] or not VERB_RE.match(verb):
            raise ValueError(f"verb {verb!r} is not registered")
        rid = str(row.get("id", ""))
        if not ID_RE.match(rid):
            raise ValueError("row id is missing or has unsafe characters")
        risk = risk_of(verb, row, self.cfg)
        plan = {"id": secrets.token_hex(8), "verb": verb, "row_id": rid, "row_sha": row_hash(row), "row_path": row_path,
                "risk": risk, "effect": str(self.cfg["verbs"][verb].get("effect", "")),
                "expires_ms": self.now_ms() + int(self.cfg["ttl_seconds"]) * 1000,
                "tries_left": int(self.cfg["max_tries"]), "last_go_ms": 0, "state": "open"}
        self._save(plan)
        self.audit("plan", plan=plan["id"], verb=verb, row=rid, risk=risk)
        return plan

    def consume(self, plan: dict) -> None:
        plan["state"] = "consumed"
        self._save(plan)
        self.audit("consume", plan=plan["id"])

    def strike(self, plan: dict) -> int:
        """One wrong phrase. Returns tries left; at zero the plan is dropped."""
        plan["tries_left"] -= 1
        if plan["tries_left"] <= 0:
            plan["state"] = "dropped"
        self._save(plan)
        self.audit("strike", plan=plan["id"], left=plan["tries_left"])
        return plan["tries_left"]


def go(plans: Plans, pid: str, phrase: str = "", load_row=None, run=None) -> tuple[int, str]:
    """Release a plan under an exclusive per-plan flock, so check-and-consume happens once.
    A go started from inside another go on the same plan (via load_row) is refused, not run twice."""
    try:
        path = plans._path(pid)
    except ValueError:
        return 4, "no such plan"
    plans.dir.mkdir(parents=True, exist_ok=True)
    os.chmod(plans.dir, 0o700)
    fd = os.open(plans.dir / f"{path.stem}.lock", os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        key = (pid, threading.get_ident())
        if key in _HELD:
            plans.audit("refused", plan=pid, why="reentrant go")
            return 2, "refused: a go on this plan is already running"
        fcntl.flock(fd, fcntl.LOCK_EX)
        _HELD.add(key)
        try:
            return _go(plans, pid, phrase, load_row, run)
        finally:
            _HELD.discard(key)
    finally:
        os.close(fd)


_HELD: set[tuple[str, int]] = set()


def _go(plans: Plans, pid: str, phrase: str = "", load_row=None, run=None) -> tuple[int, str]:
    """Release a plan. `load_row(plan)` returns the current row dict (default: re-read plan['row_path']).
    Returns (exit code, message)."""
    cfg = plans.cfg
    run = run or (lambda argv: argv_guard.run(argv, capture_output=True, text=True,
                                              timeout=60, stdin=subprocess.DEVNULL, cwd=str(ROOT)))
    plan = plans.load(pid)
    if plan is None:
        return 4, "no such plan"
    now = plans.now_ms()
    if plan.get("last_go_ms") and now - int(plan["last_go_ms"]) < int(cfg["min_gap_ms"]):
        plans.audit("ignored", plan=pid)
        return 2, "ignored: a second go arrived within the double-click guard"
    plan["last_go_ms"] = now
    if plan["state"] != "open":
        plans._save(plan)
        plans.audit("refused", plan=pid, why=plan["state"])
        return 4, f"plan is {plan['state']}"
    if now > int(plan["expires_ms"]):
        plan["state"] = "expired"
        plans._save(plan)
        plans.audit("refused", plan=pid, why="expired")
        return 4, "plan expired"
    verb = plan["verb"]
    spec = cfg["verbs"].get(verb)
    if spec is None:
        plans.audit("refused", plan=pid, why="verb not registered")
        return 2, "verb is not registered"
    try:
        row = load_row(plan) if load_row else json.loads(Path(plan["row_path"]).read_text())
    except (OSError, ValueError, TypeError):
        plans.audit("refused", plan=pid, why="row unreadable")
        plans._save(plan)
        return 2, "the row could not be re-read"
    if not isinstance(row, dict) or row_hash(row) != plan["row_sha"]:
        plan["state"] = "voided"
        plans._save(plan)
        plans.audit("refused", plan=pid, why="row changed")
        return 2, "the row changed since the plan was made; plan it again"
    need = RISKS.index(plan["risk"]) >= RISKS.index("R2")
    if need and not hmac.compare_digest(phrase.encode(), phrase_for(verb, plan["row_id"]).encode()):
        left = plans.strike(plan)
        plans.audit("refused", plan=pid, why="phrase")
        return 2, ("wrong or missing phrase; plan dropped" if left <= 0 else f"wrong or missing phrase; {left} tries left")
    plans.consume(plan)
    argv = [str(x).replace("{id}", plan["row_id"]) for x in spec.get("argv_template", [])]
    if not argv:
        plans.audit("refused", plan=pid, why="no argv")
        return 2, "verb has no command"
    try:
        r = run(argv)
    except (OSError, subprocess.SubprocessError) as e:
        plans.audit("run", plan=pid, ok=False, err=e.__class__.__name__)
        return 1, "the command could not run"
    ok = getattr(r, "returncode", 1) == 0
    plans.audit("run", plan=pid, ok=ok, verb=verb, row=plan["row_id"])
    return (0, f"done: {verb} {plan['row_id']}") if ok else (1, f"the command failed (exit {r.returncode})")


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="confirm")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--verb", required=True)
    p.add_argument("--row-json", required=True)
    g = sub.add_parser("go")
    g.add_argument("--plan", required=True)
    g.add_argument("--phrase", default="")
    try:
        a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        return 3 if e.code else 0
    plans = Plans()
    if a.cmd == "plan":
        try:
            row = json.loads(Path(a.row_json).read_text())
            if not isinstance(row, dict):
                raise ValueError("row JSON must be an object")
            plan = plans.issue(a.verb, row, str(Path(a.row_json).resolve()))
        except (OSError, ValueError) as e:
            print(f"confirm: refused: {e}", file=sys.stderr)
            return 2
        print(f"plan {plan['id']}\nrisk {plan['risk']}\neffect: {plan['effect']}")
        if RISKS.index(plan["risk"]) >= 2:
            print(f"type exactly: {phrase_for(plan['verb'], plan['row_id'])}")
        return 0
    try:
        code, msg = go(plans, a.plan, a.phrase)
    except ValueError as e:
        print(f"confirm: {e}", file=sys.stderr)
        return 2
    print(msg, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    raise SystemExit(main())

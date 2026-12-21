#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Receipts: run named steps and record each outcome as ok, degraded or not-executed.

    python3 utils/receipt.py selftest            # three synthetic steps in a temp dir, exit 0 when the contract holds
    python3 utils/receipt.py show [--dir DIR]    # summary of this host's receipt, exit 0 only when every step is ok

A step is a function that returns an Outcome. The three statuses mean:
  ok            the step ran and every input it needed was readable
  degraded      the step ran but an input was blind (unreadable file, probe returned nothing)
  not-executed  the step did not run (it raised, or it returned something that is not an Outcome)
A step that returns anything other than an Outcome is recorded degraded, never ok. Only `ok` is final:
the next run skips ok steps in the same period and retries degraded and not-executed ones. The summary
never says "ok" while any step is degraded or not executed. Each host writes its own file
(receipt-<host>.json), so two hosts never write the same path and no conflict copies appear.
Stdlib only. Never calls a shell. Example default directory: logs/receipts under the kit.

---
type: code
kind: library
purpose: Step runner that records ok, degraded or not-executed per host and never records a blind step as ok
status: active
date: 2026-12-10
pii: none
tags: [scope/utils, topic/fail-loud, topic/verification]
called_by: [smoke.py, tests/test_receipt.py]
---
Called by: smoke.py (selftest), tests/test_receipt.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

KIT = Path(__file__).resolve().parents[1]
OK, DEGRADED, NOT_EXECUTED = "ok", "degraded", "not-executed"
STATUSES = (OK, DEGRADED, NOT_EXECUTED)


@dataclass(frozen=True)
class Outcome:
    """What a step reports. Build it with ok(), degraded() or from_inputs()."""
    status: str
    detail: str = ""


def ok(detail: str = "") -> Outcome:
    """The step ran with every input readable. Called by: steps, tests."""
    return Outcome(OK, detail)


def degraded(detail: str) -> Outcome:
    """The step ran but an input was blind. Called by: steps, tests."""
    return Outcome(DEGRADED, detail)


def blind(value) -> bool:
    """True when an input cannot be trusted: None, an empty probe result, or a path that cannot be read.

    Called by: from_inputs.
    """
    if value is None:
        return True
    if isinstance(value, Path):
        try:
            with value.open("rb") as fh:
                fh.read(1)
            return False
        except OSError:
            return True
    if isinstance(value, (str, bytes, list, tuple, dict, set)):
        return len(value) == 0
    return False


def from_inputs(detail: str = "", **inputs) -> Outcome:
    """ok when no input is blind, else degraded naming every blind input.

    Called by: steps, tests.
    """
    names = sorted(k for k, v in inputs.items() if blind(v))
    if names:
        return degraded("blind input: " + ", ".join(names))
    return ok(detail)


def host_name() -> str:
    """File-safe host label: HARNESS_HOST if set, else the machine name. Called by: run_steps, show."""
    raw = os.environ.get("HARNESS_HOST") or socket.gethostname() or "host"
    return re.sub(r"[^a-z0-9-]+", "-", raw.lower()).strip("-") or "host"


def default_dir() -> Path:
    """Receipt directory: HARNESS_RECEIPT_DIR, else logs/receipts in the kit. Called by: run_steps, show."""
    return Path(os.environ.get("HARNESS_RECEIPT_DIR") or KIT / "logs" / "receipts")


def receipt_path(directory: Path, host: str) -> Path:
    """Host-suffixed receipt file. Called by: run_steps, show."""
    return Path(directory) / f"receipt-{host}.json"


def load(path: Path, period: str) -> dict:
    """Stored receipt for this period; empty when missing, unreadable or from another period.

    Called by: run_steps, show.
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"steps": {}}
    if not isinstance(data, dict) or data.get("period") != period or not isinstance(data.get("steps"), dict):
        return {"steps": {}}
    return data


def _run_one(fn: Callable[[], Outcome]) -> Outcome:
    try:
        out = fn()
    except Exception as exc:  # the step did not run to completion
        return Outcome(NOT_EXECUTED, f"{type(exc).__name__}: {str(exc)[:160]}")
    if not isinstance(out, Outcome) or out.status not in STATUSES:
        return Outcome(DEGRADED, "step returned no Outcome, so it cannot be recorded ok")
    return out


def run_steps(steps: list[tuple[str, Callable[[], Outcome]]], directory: Path | None = None,
              host: str | None = None, period: str | None = None) -> dict:
    """Run steps that are not yet ok for this period and write this host's receipt.

    Called by: smoke.py selftest, tests/test_receipt.py.
    """
    directory = Path(directory) if directory else default_dir()
    host = host or host_name()
    period = period or time.strftime("%Y-%m-%d")
    path = receipt_path(directory, host)
    data = load(path, period)
    stored = data["steps"]
    for name, fn in steps:
        prev = stored.get(name, {})
        if prev.get("status") == OK:
            continue
        out = _run_one(fn)
        stored[name] = {"status": out.status, "detail": out.detail, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        "tries": int(prev.get("tries", 0)) + 1}
    receipt = {"host": host, "period": period, "steps": stored}
    receipt["summary"] = summary(receipt)
    directory.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".receipt-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(receipt, fh, indent=2, sort_keys=True)
    os.replace(tmp, path)
    return receipt


def summary(receipt: dict) -> str:
    """One line. Starts with "ok" only when there is at least one step and every step is ok.

    Called by: run_steps, show.
    """
    steps = receipt.get("steps") or {}
    if not steps:
        return "not-executed (no steps recorded)"
    bad = {s: sorted(n for n, v in steps.items() if v.get("status") == s) for s in (DEGRADED, NOT_EXECUTED)}
    unknown = sorted(n for n, v in steps.items() if v.get("status") not in STATUSES)
    if bad[DEGRADED] or unknown:
        return "DEGRADED (" + ", ".join(bad[DEGRADED] + unknown) + ")"
    if bad[NOT_EXECUTED]:
        return "NOT-EXECUTED (" + ", ".join(bad[NOT_EXECUTED]) + ")"
    return f"ok ({len(steps)} steps)"


def selftest() -> int:
    """Contract check in a temp dir: a blind step is degraded, retried, and keeps the summary from saying ok.

    Called by: smoke.py, main.
    """
    calls = {"n": 0}

    def blind_step():
        calls["n"] += 1
        return from_inputs(cookie=None)

    with tempfile.TemporaryDirectory() as d:
        steps = [("fine", lambda: ok("done")), ("blind", blind_step), ("boom", lambda: 1 / 0)]
        first = run_steps(steps, Path(d), host="selftest", period="p")
        second = run_steps(steps, Path(d), host="selftest", period="p")
    good = (first["steps"]["fine"]["status"] == OK and first["steps"]["blind"]["status"] == DEGRADED
            and first["steps"]["boom"]["status"] == NOT_EXECUTED and calls["n"] == 2
            and second["steps"]["fine"]["tries"] == 1 and not second["summary"].startswith("ok"))
    print("receipt selftest:", "pass" if good else "FAIL")
    return 0 if good else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Receipts: ok, degraded or not-executed per step and host")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    sh = sub.add_parser("show")
    sh.add_argument("--dir", default=None)
    sh.add_argument("--period", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        return selftest()
    directory = Path(a.dir) if a.dir else default_dir()
    receipt = load(receipt_path(directory, host_name()), a.period or time.strftime("%Y-%m-%d"))
    for name, v in sorted(receipt["steps"].items()):
        print(f"{v.get('status', '?'):13} {name}  {v.get('detail', '')}")
    line = summary(receipt)
    print(line)
    return 0 if line.startswith("ok") else 1


if __name__ == "__main__":
    sys.exit(main())

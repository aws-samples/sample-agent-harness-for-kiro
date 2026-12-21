#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Dry replay: run frozen test messages through an assistant's reply function and judge the replies by rules.

You change a prompt, a steering file or a model, and want to know whether the assistant still answers the
way it did. Freeze a few input messages with the properties each reply must have, replay them offline, and
compare with the last good run.

  python3 utils/replay.py CASES.json [--reply module:function] [--baseline FILE] [--frozen] [--update-baseline]

CASES.json: {"cases": [{"id": "c1", "input": "text", "history": [{"role": "user", "text": "..."}],
  "expect": {"must_contain": ["x"], "must_not_contain": ["y"], "max_words": 40, "must_ask_when_unclear": true}}]}
  must_contain and must_not_contain match case-insensitively as substrings. must_ask_when_unclear needs a "?"
  in the reply (use it on cases whose input is deliberately vague). An unknown key under "expect" is refused,
  so a typo cannot silently turn a check off.
Reply function: reply(message, history, send) -> str. `send(text)` is a fake sender that only records; if the
function returns None the recorded texts are the reply. Default: a stub that echoes the message.
The judge is deterministic: string rules only, no model call. PASS or FAIL per case, then a summary.
Frozen-regression mode (--frozen, needs --baseline): fails only when a case listed as passing in the baseline
now fails or is missing from the cases. --update-baseline writes the current passing ids to the baseline.

Isolation: during a replay HARNESS_HOME and HARNESS_LEDGER_DIR point at a throwaway temp directory, so code
under test that writes through those variables cannot reach your real ledger, budget or state; the file
system and network are not sandboxed (a reply function that opens a real path still can).
Exit codes: 0 pass, 1 a case failed (or a regression in --frozen), 2 malformed input, 3 NOT EXECUTED
(--frozen without a readable baseline).

Called by: smoke.py (replay on tests/fixtures/replay_cases.example.json), tests/test_replay.py.
Stdlib only.

---
type: code
kind: cli
purpose: Offline replay of frozen assistant test cases with a deterministic rule judge and a frozen-regression baseline
status: active
pii: none
tags: [scope/utils, topic/replay, topic/evaluation]
---
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path

EXPECT_KEYS = {"must_contain", "must_not_contain", "max_words", "must_ask_when_unclear"}


class CaseError(Exception):
    """Malformed cases or baseline file (exit 2)."""


class FakeSender:
    """Records what the assistant tried to send. Sends nothing anywhere."""

    def __init__(self) -> None:
        self.sent: list[str] = []

    def __call__(self, text: str) -> None:
        self.sent.append(str(text))


def echo_reply(message: str, history: list, send) -> str:
    """Default stub: repeats the message so the harness runs with no assistant attached."""
    return f"Echo: {message}"


def _read_json(path: Path, what: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CaseError(f"{path}: malformed JSON in {what} ({exc.msg} at line {exc.lineno})") from None


def load_cases(path: Path) -> list[dict]:
    """Read and validate the frozen cases. Raises CaseError."""
    data = _read_json(path, "cases")
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list) or not data["cases"]:
        raise CaseError('cases file must be {"cases": [...]} with at least one case')
    seen: set[str] = set()
    for i, c in enumerate(data["cases"]):
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not c["id"]:
            raise CaseError(f"cases[{i}]: needs a string id")
        if c["id"] in seen:
            raise CaseError(f"{c['id']}: duplicate id")
        seen.add(c["id"])
        if not isinstance(c.get("input"), str):
            raise CaseError(f"{c['id']}: input must be a string")
        if not isinstance(c.get("history", []), list):
            raise CaseError(f"{c['id']}: history must be a list")
        ex = c.get("expect")
        if not isinstance(ex, dict) or not ex:
            raise CaseError(f"{c['id']}: expect must be a non-empty object")
        extra = set(ex) - EXPECT_KEYS
        if extra:
            raise CaseError(f"{c['id']}: unknown expect keys {sorted(extra)}")
        for k in ("must_contain", "must_not_contain"):
            if k in ex and not (isinstance(ex[k], list) and all(isinstance(x, str) and x for x in ex[k])):
                raise CaseError(f"{c['id']}: {k} must be a list of non-empty strings")
        if "max_words" in ex and not (isinstance(ex["max_words"], int) and not isinstance(ex["max_words"], bool)
                                      and ex["max_words"] >= 0):
            raise CaseError(f"{c['id']}: max_words must be a non-negative integer")
        if "must_ask_when_unclear" in ex and not isinstance(ex["must_ask_when_unclear"], bool):
            raise CaseError(f"{c['id']}: must_ask_when_unclear must be true or false")
    return data["cases"]


def judge(reply: str, expect: dict) -> list[str]:
    """Return the list of broken rules (empty means PASS). Deterministic string checks only."""
    low, why = reply.lower(), []
    for s in expect.get("must_contain", []):
        if s.lower() not in low:
            why.append(f"missing {s!r}")
    for s in expect.get("must_not_contain", []):
        if s.lower() in low:
            why.append(f"contains forbidden {s!r}")
    if "max_words" in expect and len(reply.split()) > expect["max_words"]:
        why.append(f"{len(reply.split())} words, limit {expect['max_words']}")
    if expect.get("must_ask_when_unclear") and "?" not in reply:
        why.append("no question asked")
    return why


@contextlib.contextmanager
def _throwaway_state():
    keys = ("HARNESS_HOME", "HARNESS_LEDGER_DIR")
    old = {k: os.environ.get(k) for k in keys}
    with tempfile.TemporaryDirectory(prefix="replay-") as tmp:
        os.environ["HARNESS_HOME"] = tmp
        os.environ["HARNESS_LEDGER_DIR"] = str(Path(tmp) / "ledger")
        try:
            yield
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def run(cases: list[dict], reply_fn=echo_reply) -> list[dict]:
    """Replay every case; one result row each: {id, passed, why, reply}. A raising reply function is a FAIL."""
    out = []
    with _throwaway_state():
        for c in cases:
            sender = FakeSender()
            try:
                got = reply_fn(c["input"], list(c.get("history", [])), sender)
                text = " ".join(sender.sent) if got is None else str(got)
                why = judge(text, c["expect"])
            except Exception as exc:  # the function under test may fail in any way
                text, why = "", [f"reply function raised {type(exc).__name__}"]
            out.append({"id": c["id"], "passed": not why, "why": why, "reply": text})
    return out


def regressions(results: list[dict], baseline_passing: list[str]) -> list[str]:
    """Ids that passed in the baseline but now fail or are absent."""
    now = {r["id"]: r["passed"] for r in results}
    return [i for i in baseline_passing if not now.get(i, False)]


def _load_baseline(path: Path) -> list[str]:
    data = _read_json(path, "baseline")
    if not isinstance(data, dict) or not isinstance(data.get("passing"), list) \
            or not all(isinstance(x, str) for x in data["passing"]):
        raise CaseError(f'{path}: baseline must be {{"passing": [ids]}}')
    return data["passing"]


def _import_reply(spec: str):
    mod, _, fn = spec.partition(":")
    if not mod or not fn:
        raise CaseError("--reply must look like module:function")
    sys.path.insert(0, os.getcwd())
    try:
        return getattr(importlib.import_module(mod), fn)
    except (ImportError, AttributeError) as exc:
        raise CaseError(f"cannot load reply function {spec}: {exc}") from None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cases")
    ap.add_argument("--reply")
    ap.add_argument("--baseline")
    ap.add_argument("--frozen", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args(argv)
    try:
        cases = load_cases(Path(args.cases))
        fn = _import_reply(args.reply) if args.reply else echo_reply
        base = None
        if args.frozen:
            if not args.baseline or not Path(args.baseline).exists():
                print("NOT EXECUTED: --frozen needs an existing --baseline file", file=sys.stderr)
                return 3
            base = _load_baseline(Path(args.baseline))
    except (CaseError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    results = run(cases, fn)
    for r in results:
        print(f"{'PASS' if r['passed'] else 'FAIL'} {r['id']}" + ("" if r["passed"] else ": " + "; ".join(r["why"])))
    npass = sum(r["passed"] for r in results)
    print(f"{npass}/{len(results)} cases pass")
    if args.update_baseline:
        if not args.baseline:
            print("error: --update-baseline needs --baseline", file=sys.stderr)
            return 2
        Path(args.baseline).write_text(json.dumps({"passing": sorted(r["id"] for r in results if r["passed"])}, indent=2) + "\n")
        print(f"baseline written: {args.baseline}")
    if base is not None:
        bad = regressions(results, base)
        for i in bad:
            print(f"REGRESSION {i}: passed in the baseline, fails or is missing now")
        return 1 if bad else 0
    return 0 if npass == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())

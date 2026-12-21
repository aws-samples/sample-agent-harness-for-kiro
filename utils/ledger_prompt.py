#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Generate and check the ledger block of a restart prompt.

A restart prompt written from memory drops the questions that were still open. This writes the
section from the ledger instead, with a hash of the open items, and checks a finished prompt.

  python3 utils/ledger_prompt.py block [--session TEXT ...]   print the block (append it to the prompt)
  python3 utils/ledger_prompt.py check PROMPT.md [--require]   exit 0 pass, 1 problems, 2 usage

`check` fails when: an open item id is missing from the prompt; the hash no longer matches the open
items (the ledger changed after the block was written); a waiting item has no recommendation; the
ledger cannot be read (fails closed). A prompt with no ledger block passes with a note, unless
--require is given (then the missing block is a failure). It only reads and prints.

Called by: workflows/restart.md (block when writing the start prompt, check before saying "safe to
restart"), tests/test_ledger.py.
Honest limit: the hash proves the block matches the ledger at check time, not that the ledger
holds everything. Opening an item for each ask that outlives a turn is a rule, not a mechanism.
Stdlib only.

---
type: code
kind: cli
purpose: Write and verify the work-ledger section of a restart prompt
status: active
pii: none
tags: [scope/utils, topic/ledger, topic/restart]
---
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils import ledger  # noqa: E402

BEGIN = "<!-- ledger:begin sha={sha} -->"
END = "<!-- ledger:end -->"
_BEGIN_RE = re.compile(r"<!-- ledger:begin sha=(\w+) -->")


def _open(its: dict) -> list[dict]:
    return [x for x in its.values() if x["state"] not in ledger.TERMINAL]


def digest(its: dict) -> str:
    """Short hash over each open item's id, state, title, question, recommendation and not_before. Called by: block, check."""
    raw = "\n".join("|".join(x[k] for k in ("id", "state", "title", "decision", "recommendation", "not_before"))
                    for x in sorted(_open(its), key=lambda x: x["id"]))
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


def block(its: dict | None = None, sessions: list[str] | None = None, today: str | None = None) -> str:
    """The block: waiting on the user, other open items, parked items, live sessions. Called by: main."""
    its = ledger.items() if its is None else its
    op = _open(its)
    park = [x for x in op if ledger.parked(x, today)]
    wait = [x for x in op if x["state"] == "waiting-on-user" and x not in park]
    rest = [x for x in op if x not in wait and x not in park]
    out = [BEGIN.format(sha=digest(its)), "## Work ledger (generated; regenerate, never edit)", "", "### Waiting on the user"]
    out += [f"- {x['id']} {x['title']} | Q: {x['decision']} | rec: {x['recommendation'] or '(none yet)'}" for x in wait] or ["- nothing"]
    out += ["", "### Other open items"] + ([f"- {x['id']} [{x['state']}] {x['title']}" for x in rest] or ["- none"])
    out += ["", "### Parked (not before a date)"] + ([f"- {x['id']} until {x['not_before']}: {x['title']}" for x in park] or ["- none"])
    out += ["", "### Live sessions"] + ([f"- {s}" for s in sessions] if sessions else ["- none listed"])
    return "\n".join(out + ["", END, ""])


def check(path: Path, its: dict | None = None, require: bool = False) -> list[str]:
    """Problems in a prompt's ledger block; an empty list means pass. Fails closed on any read error. Called by: main."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as e:
        return [f"prompt unreadable: {e}"]
    m = _BEGIN_RE.search(text)
    if not m:
        return ["no ledger block in the prompt (run: ledger_prompt.py block)"] if require else []
    try:
        its = ledger.items() if its is None else its
    except OSError as e:
        return [f"ledger unreadable: {e}"]
    bad = [f"{x['id']} missing from the prompt" for x in _open(its) if x["id"] not in text]
    if m.group(1) != digest(its):
        bad.append("ledger changed since this block was generated: re-run `ledger_prompt.py block`")
    bad += [f"{x['id']} waits on the user with no recommendation" for x in _open(its)
            if x["state"] == "waiting-on-user" and not x["recommendation"]]
    return bad


def main(argv: list[str]) -> int:
    if argv and argv[0] == "block":
        sess, rest = [], argv[1:]
        while rest:
            if rest[0] != "--session" or len(rest) < 2:
                print(__doc__.split("\n\n")[1], file=sys.stderr)
                return 2
            sess.append(rest[1])
            rest = rest[2:]
        try:
            print(block(sessions=sess), end="")
        except OSError as e:
            print(f"ledger unreadable: {e}", file=sys.stderr)
            return 1
        return 0
    if len(argv) >= 2 and argv[0] == "check" and set(argv[2:]) <= {"--require"}:
        bad = check(Path(argv[1]), require="--require" in argv[2:])
        if bad:
            print("LEDGER CHECK FAILED:\n" + "\n".join(f"- {b}" for b in bad))
            return 1
        print("ledger check: ok" if _BEGIN_RE.search(Path(argv[1]).read_text(encoding="utf-8")) else "ledger check: no block (not a master prompt)")
        return 0
    print("usage: ledger_prompt.py block [--session TEXT ...] | check PROMPT.md [--require]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

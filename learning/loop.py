# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""CLI for the learning loop. Run from the kit root (or set HARNESS_HOME).

    python3 -m learning.loop status
    python3 -m learning.loop analyze              # observations -> state + pending candidates
    python3 -m learning.loop promote              # dry run: show merit decisions and ids
    python3 -m learning.loop promote --apply --approve ID [--approve ID] [--reject ID]
                                                  # write ONLY the approved ids
    python3 -m learning.loop promote --apply --interactive   # y/n/skip per candidate (tty)
    python3 -m learning.loop review               # cluster + pre-verdict ledger (read-only)
    python3 -m learning.loop consolidate          # skill-overlap proposals (read-only)
    python3 -m learning.loop recall "<topic>"     # what the brain already knows

Every command prints JSON. With the loop disabled, analyze/promote do nothing and say so.

---
type: code
kind: cli
purpose: Command-line entry point for the learning loop
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/cli]
---
"""
from __future__ import annotations

import argparse
import json
import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learning import consolidate, instincts, promote, recall, review, schema  # noqa: E402
from learning.config import enabled, load_config, path  # noqa: E402


def status(cfg: dict) -> dict:
    learned = schema.active_count(schema.parse_file(path(cfg, "learned")))
    obs = path(cfg, "observations")
    return {"enabled": enabled(cfg), "observations": sum(1 for _ in open(obs)) if obs.exists() else 0,
            "pending_candidates": instincts.pending_count(cfg), "max_pending": cfg["max_pending"],
            "learned_rules": learned, "cap_active": cfg["cap_active"]}


def _ids(values) -> set:
    return {x.strip() for v in values for x in str(v).split(",") if x.strip()}


def _promote(cfg: dict, args) -> dict:
    approve, reject = _ids(args.approve), _ids(args.reject)
    if args.apply and args.interactive:
        if not sys.stdin.isatty():
            return {"enabled": enabled(cfg), "apply": False,
                    "note": "--interactive needs a terminal; pass --approve ID instead"}
        for d in promote.process_pending(cfg, apply=False):
            if not d.get("id"):
                continue
            ans = input(f"[{d['id']}] {d['decision']} {d.get('trigger')!r}  approve? [y/n/s] ").strip().lower()
            (approve if ans == "y" else reject if ans == "n" else set()).add(d["id"])
    decisions = promote.process_pending(cfg, apply=args.apply, approve=approve, reject=reject)
    out = {"enabled": enabled(cfg), "apply": args.apply, "approved": sorted(approve),
           "rejected": sorted(reject), "decisions": decisions}
    if args.apply and not (approve or reject):
        out["note"] = ("--apply without --approve/--reject ids changes nothing; pick ids from "
                       "this list")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="learning.loop", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", help="harness home (default: $HARNESS_HOME or the kit root)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("analyze")
    p = sub.add_parser("promote")
    p.add_argument("--apply", action="store_true", help="write approved rules (default: dry run)")
    p.add_argument("--approve", action="append", default=[], metavar="ID",
                   help="candidate id to promote (repeat, or comma-separated)")
    p.add_argument("--reject", action="append", default=[], metavar="ID",
                   help="candidate id to archive without a rule")
    p.add_argument("--interactive", action="store_true", help="ask y/n per candidate on a tty")
    sub.add_parser("review")
    sub.add_parser("consolidate")
    r = sub.add_parser("recall")
    r.add_argument("topic")
    args = ap.parse_args(argv)
    cfg = load_config(args.root)
    if args.cmd == "status":
        out = status(cfg)
    elif args.cmd == "analyze":
        out = instincts.run(cfg)
    elif args.cmd == "promote":
        out = _promote(cfg, args)
    elif args.cmd == "review":
        out = review.build(cfg)
    elif args.cmd == "consolidate":
        out = {"proposals": consolidate.overlap(cfg)}
    else:
        out = {"hits": recall.recall(cfg, args.topic)}
    if not enabled(cfg) and args.cmd in ("analyze", "promote"):
        out["note"] = "learning loop is OFF: set enabled=true in learning/config.json or HARNESS_LEARNING_ENABLED=1"
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())

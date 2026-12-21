#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Approve the last send the outbound gate blocked, bound to that exact call.

Lives in hooks/lib/ because it is a CLI, not a hook (hooks/*.py are registered hooks).

Usage (run it after the user said "send it" for the content shown in chat):
  python3 hooks/lib/approve.py --last          # show the blocked call and write the bound token
  python3 hooks/lib/approve.py --last --show   # show only, write nothing

The token holds the sha256 of the tool name plus the full tool input, so it approves only that
call (same recipients, same subject, same body), once, within ttl_seconds (gate-tools.json).
Retry the identical call after running this. A changed call needs a new approval.

Refuses in headless runs (HARNESS_HEADLESS=1) and when the last blocked call is older than
max_age_seconds (default 600): re-run the send so the gate records it fresh.
This is a speed bump against mistakes, not a security boundary; see README, Security.
Exit: 0 written/shown, 1 nothing to approve, 2 refused.

---
type: code
kind: cli
purpose: Approve the last send the outbound gate blocked, bound to that exact call
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/cli]
---
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import approval  # noqa: E402
import event as ev  # noqa: E402

MAX_AGE = 600


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--last", action="store_true", required=True,
                    help="approve the most recent blocked send")
    ap.add_argument("--show", action="store_true", help="print it, write nothing")
    a = ap.parse_args(argv)
    if os.environ.get("HARNESS_HEADLESS") == "1" and not a.show:
        print("approve: refused in a headless run (HARNESS_HEADLESS=1); unattended sends stay "
              "drafts.", file=sys.stderr)
        return 2
    row = approval.last_blocked()
    if not row:
        print("approve: no blocked send recorded in logs/outbound-blocked.jsonl", file=sys.stderr)
        return 1
    age = time.time() - float(row.get("ts", 0))
    recips = ", ".join(row.get("recipients") or []) or "(none listed)"
    print(f"Blocked call: {row.get('tool')} -> {recips}")
    if row.get("subject"):
        print(f"  subject: {row['subject']}")
    print(f"  body: {row.get('body_chars', 0)} chars, hash {row['hash'][:12]}, {int(age)}s ago")
    if a.show:
        return 0
    if age > MAX_AGE:
        print(f"approve: that blocked call is {int(age)}s old (max {MAX_AGE}s); retry the send "
              "so the gate records it again, then approve.", file=sys.stderr)
        return 2
    cfg = ev.load_json_config("gate-tools.json", {})
    path = approval.token_path(cfg if isinstance(cfg, dict) else {})
    approval.write_token(path, row["hash"], str(row.get("tool")))
    ttl = int(((cfg or {}).get("confirm_token") or {}).get("ttl_seconds", 120))
    print(f"Approved once, for this exact call, for {ttl}s. Retry the identical call now.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

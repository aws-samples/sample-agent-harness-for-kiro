#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Attention digest: what needs a human first, from small per-session status files.

Reads <dir>/*.json (default .harness/status) with fields: session, state in
{working, waiting, blocked, idle, done}, updated (ISO-8601 or epoch seconds), note.
Ranking: blocked first, then waiting, then stale working (not updated within --stale-minutes,
default 30). Everything else is omitted. Read-only: never writes.
It also reads the output of utils/watch.py (--watch FILE, default <DIR>/../watch/attention.json) when
that file exists: the watcher's items are ranked with the same states, a duplicate of something the
status files already show is dropped, and an unreadable or stale watch file is itself shown, because
a watcher that stopped is not "nothing needs attention".

Usage:
  python3 utils/attention.py [--dir DIR] [--top N] [--json] [--stale-minutes M] [--watch FILE]
Exit 0. Stdlib only.
Called by: docs (orchestration section), utils/watch.py (reads parse_time and load), tests/test_orchestration.py, tests/test_watch.py

---
type: code
kind: cli
purpose: Attention digest: what needs a human first, from small per-session status files
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

STATES = {"working", "waiting", "blocked", "idle", "done"}
RANK = {"blocked": 0, "waiting": 1, "host-pressure": 1, "awaiting-human": 1, "unreadable": 2, "unknown state": 2,
        "source-dark": 2, "watch-unhealthy": 2, "watch-stale": 2, "stale": 3, "stalled": 3, "mid-turn-too-long": 3}
# a watch item that says the same thing as a status-file item for the same session is not shown twice
DUPLICATE_OF = {"stalled": "stale", "awaiting-human": "waiting"}
WATCH_KINDS = {"stalled", "mid-turn-too-long", "awaiting-human", "host-pressure", "source-dark", "watch-unhealthy"}


def parse_time(v) -> float | None:
    """Epoch seconds, or None when missing, malformed or not finite (NaN/Infinity count as unknown)."""
    try:
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            t = float(v)
            t = t / 1000 if t > 1e11 else t  # millisecond epoch
        else:
            d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            t = (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except (ValueError, OverflowError, OSError, TypeError):
        return None
    return t if math.isfinite(t) else None


def load(d: Path) -> list[dict]:
    out = []
    for p in sorted(d.glob("*.json")):
        try:
            r = json.loads(p.read_text())
        except (OSError, ValueError):
            out.append({"session": p.stem, "state": "unreadable", "note": "file is not readable JSON"})
            continue
        if not isinstance(r, dict) or not r.get("session"):
            out.append({"session": p.stem, "state": "unreadable", "note": "no session field"})
            continue
        state = str(r.get("state", "")).strip().lower()
        if state not in STATES:
            out.append({**r, "state": "unknown state", "note": f"state {str(r.get('state'))[:30]!r}"})
            continue
        out.append({**r, "state": state})
    return out


def digest(records: list[dict], now: float, stale_minutes: float = 30) -> list[dict]:
    items = []
    for r in records:
        try:
            item = _one(r, now, stale_minutes)
        except Exception:  # noqa: BLE001 - one bad record must never break the digest
            item = {"session": str(r.get("session", "?")) if isinstance(r, dict) else "?", "attention": "unreadable",
                    "age_minutes": None, "note": "record could not be evaluated"}
        if item:
            items.append(item)
    # blocked/waiting: oldest first; stale: longest silent first
    items.sort(key=lambda i: (RANK[i["attention"]], -(max(i["age_minutes"], 0) if i["age_minutes"] is not None else 1e9), str(i["session"])))
    return items


def _one(r: dict, now: float, stale_minutes: float) -> dict | None:
    t = parse_time(r.get("updated"))
    age = (now - t) / 60 if t is not None else None
    if age is not None and not math.isfinite(age):
        age = None
    kind = str(r["state"]).strip().lower()
    if kind == "working":
        if age is not None and 0 <= age <= stale_minutes:
            return None
        kind = "stale"  # unknown or negative (future-dated) age counts as stale: fail toward attention
    elif kind not in RANK:
        return None
    return {"session": str(r["session"]), "attention": kind, "age_minutes": None if age is None else round(age),
            "note": str(r.get("note", ""))[:120]}


def watch_items(path: Path, now: float, stale_minutes: float = 30) -> list[dict]:
    """Items from utils/watch.py output. No file: no items (the watcher is off). A file that cannot be read,
    has the wrong shape or is older than stale_minutes is reported as an item, never skipped."""
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text())
        items, gen = data["items"], parse_time(data["generated_at"])
        if not isinstance(items, list) or gen is None:
            raise ValueError("shape")
    except (OSError, ValueError, KeyError, TypeError):
        return [{"session": "watch", "attention": "unreadable", "age_minutes": None, "note": "watch output is not readable"}]
    out = []
    age = (now - gen) / 60
    if not -1 <= age <= stale_minutes:  # a minute of clock skew is tolerated, a future-dated file is not
        out.append({"session": "watch", "attention": "watch-stale", "age_minutes": round(age),
                    "note": "watcher output is old or future-dated: the watcher may have stopped"})
    for i in items:
        if not isinstance(i, dict):
            continue
        kind = str(i.get("kind", ""))
        first = parse_time(i.get("first_seen"))
        out.append({"session": str(i.get("session") or i.get("id") or "watch")[:60],
                    "attention": kind if kind in WATCH_KINDS else "unknown state",
                    "age_minutes": None if first is None else round((now - first) / 60),
                    "note": f"[{str(i.get('confidence', '?'))[:10]}] {str(i.get('evidence', ''))[:100]}"})
    return out


def merge_watch(items: list[dict], extra: list[dict]) -> list[dict]:
    have = {(i["session"], i["attention"]) for i in items}
    keep = [e for e in extra if (e["session"], DUPLICATE_OF.get(e["attention"])) not in have
            and (e["session"], e["attention"]) not in have]
    out = items + keep
    out.sort(key=lambda i: (RANK[i["attention"]], -(max(i["age_minutes"], 0) if i["age_minutes"] is not None else 1e9), str(i["session"])))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="ranked attention digest")
    ap.add_argument("--dir", default=".harness/status")
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--stale-minutes", type=float, default=30)
    ap.add_argument("--watch", default=None, help="utils/watch.py output (default: <dir>/../watch/attention.json)")
    a = ap.parse_args(argv)
    d = Path(a.dir)
    now = time.time()
    items = digest(load(d), now, a.stale_minutes) if d.is_dir() else []
    items = merge_watch(items, watch_items(Path(a.watch) if a.watch else d.parent / "watch" / "attention.json", now, a.stale_minutes))
    if a.top > 0:
        items = items[: a.top]
    if a.json:
        print(json.dumps(items, indent=2))
    elif not items:
        print("nothing needs attention")
    else:
        for i in items:
            age = "?" if i["age_minutes"] is None else f"{i['age_minutes']}m"
            print(f"{i['attention']:8} {i['session']}  ({age})  {i['note']}".rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

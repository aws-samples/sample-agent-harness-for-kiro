#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Standing orders as data: record "always / never" preferences once, render them into steering, catch conflicts.

A preference you state in chat ("never X", "from now on Y") is lost at the next restart unless it is
written down. This tool keeps each one as a row in a JSON file, renders the always-on steering
markdown from those rows, and checks that the rows do not contradict each other.

  add --order TEXT --quote "your own words" [--date YYYY-MM-DD]   append a PROVISIONAL order (refuses a conflict)
  list                          table of id, status, order
  render [--write]              print the steering markdown, or write it to --out
  check                         exact duplicates and always-X vs never-X pairs; exit 1 on any
  verify-render                 exit 1 when the rendered file is stale or hand-edited vs the data

Options on every command: --data PATH (default config/standing-orders.json under HARNESS_HOME or the kit),
--out PATH (default .kiro/steering/standing-orders.md under the same root).
Exit codes: 0 ok, 1 conflict or stale render, 2 refused or malformed input, 3 NOT EXECUTED (no data file).

Rows: id SO-001.., order (one line, 500 characters or fewer), status provisional|confirmed, source (the
quote, 1,000 characters or fewer), date. `add` only ever writes provisional. Making an order confirmed is a
human edit of the data file; the tool has no command for it on purpose. Retired orders (status retired) stay
in the data and are skipped by check and render.
The conflict check is keyword based: it finds "always X" against "never X" when the two share most of their
key words. It misses paraphrases and negations it does not know. Treat a clean check as "no obvious clash".
Rendered text enters the model's instructions, so it carries the order text and status only, never the quote.

Called by: smoke.py (standing_orders add, check, render, verify-render in a temp dir), tests/test_standing_orders.py.
Stdlib only.

---
type: code
kind: cli
purpose: Standing orders as JSON data with add, list, render to steering, conflict check and stale-render check
status: active
pii: none
tags: [scope/utils, topic/standing-orders, topic/rules-as-data]
---
"""
from __future__ import annotations

import argparse
import datetime as _dt
import fcntl
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("HARNESS_HOME") or KIT)
DATA_REL = "config/standing-orders.json"
OUT_REL = ".kiro/steering/standing-orders.md"
STATUSES = ("provisional", "confirmed", "retired")
MAX_ORDER, MAX_QUOTE = 500, 1000
HASH_RE = re.compile(r"sha256:([0-9a-f]{64})")
ID_RE = re.compile(r"^SO-(\d{3,})$")
POLARITY = re.compile(r"\b(always|never|do not|don't|dont|must not|stop)\b", re.I)
STOP = set("the a an to of in on for and or with my your our is are be it that this at by as from you i we do not "
           "dont don't must when then any all every each should will can".split())
# example value: a pair is a conflict when this share of the smaller keyword set is common.
OVERLAP = 0.7


class OrdersError(Exception):
    """Malformed data or refused input (exit 2)."""


def _paths(args) -> tuple[Path, Path]:
    return (Path(args.data) if args.data else ROOT / DATA_REL,
            Path(args.out) if args.out else ROOT / OUT_REL)


def load(path: Path) -> list[dict]:
    """Read and validate the orders list. Raises OrdersError on malformed JSON or rows, FileNotFoundError if absent."""
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise OrdersError(f"{path}: malformed JSON ({exc.msg} at line {exc.lineno})") from None
    if not isinstance(data, dict) or not isinstance(data.get("orders"), list):
        raise OrdersError(f'{path}: expected an object with an "orders" list')
    seen: set[str] = set()
    for i, o in enumerate(data["orders"]):
        if not isinstance(o, dict):
            raise OrdersError(f"orders[{i}]: not an object")
        oid = o.get("id")
        if not isinstance(oid, str) or not ID_RE.match(oid):
            raise OrdersError(f"orders[{i}]: id must look like SO-001")
        if oid in seen:
            raise OrdersError(f"{oid}: duplicate id")
        seen.add(oid)
        for k in ("order", "source", "date"):
            if not isinstance(o.get(k), str) or not o[k].strip():
                raise OrdersError(f"{oid}: missing {k}")
        if o.get("status") not in STATUSES:
            raise OrdersError(f"{oid}: status must be one of {list(STATUSES)}")
        if "\n" in o["order"] or "\r" in o["order"] or len(o["order"]) > MAX_ORDER:
            raise OrdersError(f"{oid}: order must be one line of {MAX_ORDER} characters or fewer")
    return data["orders"]


def _norm(t: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", t.lower()).split())


def _stance(text: str) -> tuple[int, set[str]] | None:
    """(+1 always / -1 never, keywords after the first polarity word), or None when there is no polarity word."""
    m = POLARITY.search(text)
    if not m:
        return None
    sign = 1 if m.group(1).lower() == "always" else -1
    words = {w for w in _norm(text[m.end():]).split() if w not in STOP and len(w) > 2}
    return sign, words


def conflicts(orders: list[dict]) -> list[tuple[str, str, str]]:
    """(id, id, kind) for each exact duplicate or keyword conflict among non-retired orders."""
    live = [o for o in orders if o["status"] != "retired"]
    out = []
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            if _norm(a["order"]) == _norm(b["order"]):
                out.append((a["id"], b["id"], "duplicate"))
                continue
            sa, sb = _stance(a["order"]), _stance(b["order"])
            if not sa or not sb or sa[0] == sb[0] or not sa[1] or not sb[1]:
                continue
            if len(sa[1] & sb[1]) / min(len(sa[1]), len(sb[1])) >= OVERLAP:
                out.append((a["id"], b["id"], "conflict"))
    return out


def render_text(orders: list[dict]) -> str:
    """The steering markdown. Deterministic: same data, same bytes. Quotes are left out on purpose."""
    live = [o for o in orders if o["status"] != "retired"]
    canon = json.dumps([[o["id"], o["order"], o["status"]] for o in live], sort_keys=True)
    digest = hashlib.sha256(canon.encode()).hexdigest()
    lines = [f"<!-- GENERATED from {DATA_REL}, do not edit. Edit the data and run render --write. sha256:{digest} -->",
             "# Standing orders", "",
             "Provisional orders were recorded from the user's words and are not yet confirmed. Follow both kinds.", ""]
    for status, title in (("confirmed", "Confirmed"), ("provisional", "Provisional")):
        rows = [o for o in live if o["status"] == status]
        if rows:
            lines += [f"## {title}"] + [f"- {o['id']}: {o['order']}" for o in rows] + [""]
    return "\n".join(lines).rstrip("\n") + "\n"


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".so-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def cmd_add(args) -> int:
    data, _ = _paths(args)
    order, quote = (args.order or "").strip(), (args.quote or "").strip()
    if not order or not quote:
        print("refused: --order and --quote are both required (the quote is the user's own words)", file=sys.stderr)
        return 2
    if "\n" in order or len(order) > MAX_ORDER or len(quote) > MAX_QUOTE:
        print(f"refused: order must be one line of {MAX_ORDER} characters or fewer, quote {MAX_QUOTE} or fewer", file=sys.stderr)
        return 2
    date = args.date or _dt.date.today().isoformat()
    try:
        _dt.date.fromisoformat(date)
    except ValueError:
        print("refused: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    data.parent.mkdir(parents=True, exist_ok=True)
    with open(str(data) + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        orders = load(data) if data.exists() else []
        n = max([int(ID_RE.match(o["id"]).group(1)) for o in orders] + [0]) + 1
        new = {"id": f"SO-{n:03d}", "order": order, "status": "provisional", "source": quote, "date": date}
        bad = conflicts(orders + [new])
        if bad:
            for a, b, kind in bad:
                print(f"refused: {kind} between {a} and {b}. Retire or reword the old order first.", file=sys.stderr)
            return 2
        _atomic_write(data, json.dumps({"orders": orders + [new]}, indent=2, ensure_ascii=False) + "\n")
    print(f"Standing order {new['id']} (provisional): {order}")
    return 0


def _load_or_exit(path: Path):
    if not path.exists():
        print(f"NOT EXECUTED: no data file at {path}", file=sys.stderr)
        return None
    return load(path)


def cmd_list(args) -> int:
    data, _ = _paths(args)
    orders = _load_or_exit(data)
    if orders is None:
        return 3
    print("id      status       order")
    for o in orders:
        print(f"{o['id']:<7} {o['status']:<12} {o['order']}")
    return 0


def cmd_render(args) -> int:
    data, out = _paths(args)
    orders = _load_or_exit(data)
    if orders is None:
        return 3
    text = render_text(orders)
    if args.write:
        _atomic_write(out, text)
        print(f"wrote {out}")
    else:
        sys.stdout.write(text)
    return 0


def cmd_check(args) -> int:
    data, _ = _paths(args)
    orders = _load_or_exit(data)
    if orders is None:
        return 3
    bad = conflicts(orders)
    for a, b, kind in bad:
        print(f"FAIL {kind}: {a} vs {b}")
    if not bad:
        print(f"PASS: {len(orders)} orders, no duplicate or always/never conflict found (keyword check only)")
    return 1 if bad else 0


def cmd_verify(args) -> int:
    data, out = _paths(args)
    orders = _load_or_exit(data)
    if orders is None:
        return 3
    if not out.exists():
        print(f"FAIL: rendered file missing: {out}")
        return 1
    if out.read_text(encoding="utf-8") != render_text(orders):
        print(f"FAIL: {out} is stale or hand-edited. Run: render --write")
        return 1
    print("PASS: rendered file matches the data")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data")
    common.add_argument("--out")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add", parents=[common])
    p.add_argument("--order")
    p.add_argument("--quote")
    p.add_argument("--date")
    sub.add_parser("list", parents=[common])
    p = sub.add_parser("render", parents=[common])
    p.add_argument("--write", action="store_true")
    sub.add_parser("check", parents=[common])
    sub.add_parser("verify-render", parents=[common])
    args = ap.parse_args(argv)
    fn = {"add": cmd_add, "list": cmd_list, "render": cmd_render, "check": cmd_check, "verify-render": cmd_verify}[args.cmd]
    try:
        return fn(args)
    except (OrdersError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Asks inbox: collect what sessions need from the human, once.

Each session keeps a status file with an "Asks for the operator" section. This tool reads those
sections and creates a single ledger item for each different request (kind decision, waiting-on-user, source = session,
xref `ask:<key>`), then prints one batched table grouped by session. A default or expiry written in an
ask is stored and shown, never applied on anyone's behalf.

  asks.py ingest [--go]    dry run by default: lists what would be opened
  asks.py batch            numbered table grouped by session, plus "waiting on you" counts
Exit 0; 3 bad arguments.

Dedupe key: first 12 hex of sha256 over the lowercased, whitespace-collapsed ask text. An ask whose key
already exists on a ledger item in ANY state is skipped; changed text is a new ask. Optional inline tags
are parsed, not applied: `[H1]`..`[H3]`, `rec: ...`, `default: ...`, `expires: YYYY-MM-DD`.
Status text is untrusted: stored as data, capped at 300 characters, never executed. No network unless the
operator sets `remote_pull_cmd` (literal argv printing remote files joined by `=== name` lines).
Config: config/asks.json (HARNESS_CONFIG_DIR overrides the directory).
Called by: tests/test_asks.py, the day-start workflow. Stdlib only.

---
type: code
kind: cli
purpose: Turn each new ask in session status files into one ledger item and show a batched table
status: active
pii: none
tags: [scope/utils, topic/ledger, topic/asks]
---
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402
import ledger  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
CAP = 300
_DEFAULT = {"status_globs": ["status/status-*.md"], "section_title": "Asks for the operator",
            "remote_pull_cmd": [], "class_tags": ["H1", "H2", "H3"]}
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*\S)\s*$")
_MARK = re.compile(r"\b(rec|default|expires):\s*", re.IGNORECASE)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def config() -> dict:
    cfg = dict(_DEFAULT)
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "asks.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def key_of(text: str) -> str:
    return hashlib.sha256(" ".join(text.lower().split()).encode()).hexdigest()[:12]


def parse_section(text: str, title: str) -> list[str]:
    """Bullet or numbered lines under the heading `title`, up to the next heading. Empty/none skipped."""
    out, inside = [], False
    for ln in text.splitlines():
        if ln.lstrip().startswith("#"):
            inside = ln.lstrip("# \t").strip().lower() == title.lower()
            continue
        if not inside:
            continue
        m = _BULLET.match(ln)
        if not m:
            continue
        body = m.group(1).strip()
        if body.rstrip(".").strip().lower() in ("", "none", "-", "n/a"):
            continue
        out.append(body)
    return out


def parse_tags(text: str, classes: list[str]) -> dict:
    """Pull class, rec, default, expires out of one ask. Values are data only."""
    tags = {"class": "", "rec": "", "default": "", "expires": ""}
    for c in classes:
        if re.search(r"\[" + re.escape(c) + r"\]", text):
            tags["class"] = c
            break
    marks = list(_MARK.finditer(text))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        val = text[m.end():end].strip().rstrip(";,|").strip()
        k = m.group(1).lower()
        if k == "expires":
            d = _DATE.search(val)
            val = d.group(0) if d else ""
        if val and not tags[k]:
            tags[k] = val[:CAP]
    return tags


def collect(cfg: dict) -> tuple[list[tuple[str, str]], list[str]]:
    """(session, ask text) pairs and warnings. Local files first, then the optional remote pull."""
    asks, warns = [], []
    seen_files = set()
    for pat in cfg.get("status_globs", []):
        for p in sorted(ROOT.glob(pat)) if not os.path.isabs(pat) else sorted(Path("/").glob(pat.lstrip("/"))):
            if p in seen_files or not p.is_file():
                continue
            seen_files.add(p)
            name = re.sub(r"^status-", "", p.stem)
            try:
                for a in parse_section(p.read_text(encoding="utf-8", errors="replace"), cfg["section_title"]):
                    asks.append((name, a))
            except OSError:
                warns.append(f"unreadable: {p.name}")
    argv = [str(x) for x in cfg.get("remote_pull_cmd") or []]
    if argv:
        try:
            r = argv_guard.run(argv, capture_output=True, text=True, timeout=60,
                               stdin=subprocess.DEVNULL)
            if r.returncode != 0:
                raise OSError(r.returncode)
            chunks = re.split(r"(?m)^=== *(.+?) *$", r.stdout)
            for i in range(1, len(chunks) - 1, 2):
                name = re.sub(r"[^A-Za-z0-9._-]", "-", re.sub(r"^status-|\.md$", "", chunks[i].strip()))[:48]
                for a in parse_section(chunks[i + 1], cfg["section_title"]):
                    asks.append((name, a))
        except (OSError, subprocess.SubprocessError):
            warns.append("remote unreadable")
    return asks, warns


def ingest(go: bool, cfg: dict | None = None) -> list[str]:
    cfg = cfg or config()
    asks, warns = collect(cfg)
    known = {x["xref"] for x in ledger.items().values() if x.get("xref", "").startswith("ask:")}
    out = list(warns)
    for session, text in asks:
        key = key_of(text)
        if f"ask:{key}" in known:
            continue
        known.add(f"ask:{key}")
        t = parse_tags(text, cfg.get("class_tags", []))
        shown = "".join(c for c in text if c.isprintable())[:CAP]
        if go:
            iid = ledger.open_item({"title": shown, "kind": "decision", "state": "waiting-on-user",
                                    "decision": shown, "recommendation": t["rec"] or "none given",
                                    "source": session, "xref": f"ask:{key}", "class": t["class"],
                                    "default": t["default"], "expires": t["expires"]}, actor="asks")
            out.append(f"opened {iid} [{session}] {shown[:80]}")
        else:
            out.append(f"would open [{session}] ask:{key} {shown[:80]}")
    return out


def _age(created: str, now: datetime) -> str:
    try:
        s = (now - datetime.fromisoformat(created)).total_seconds()
    except ValueError:
        return "?"
    return f"{int(s // 86400)}d" if s >= 86400 else f"{int(s // 3600)}h"


def batch(now: datetime | None = None) -> list[str]:
    now = now or datetime.now().astimezone()
    rows = [x for x in ledger.items().values()
            if x.get("xref", "").startswith("ask:") and x["state"] == "waiting-on-user"]
    rows.sort(key=lambda x: (x["source"], x["created"], x["id"]))
    if not rows:
        return ["no asks waiting on you"]
    out = ["# | session | ask | rec | class | age"]
    for n, x in enumerate(rows, 1):
        ask = x["decision"]
        extras = ([f"default: {x['default']}"] if x.get("default") else []) + \
                 ([f"expires: {x['expires']}"] if x.get("expires") else [])
        if extras:
            ask += " [" + "; ".join(extras) + "]"
        rec = x["recommendation"]
        if rec == "none given":
            rec = "none given (!)"
        out.append(f"{n} | {x['source']} | {ask} | {rec} | {x.get('class') or '-'} | {_age(x['created'], now)}")
    counts: dict[str, int] = {}
    for x in rows:
        counts[x["source"]] = counts.get(x["source"], 0) + 1
    out.append("waiting on you: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f" (total {len(rows)})")
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="asks")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("ingest")
    g.add_argument("--go", action="store_true")
    sub.add_parser("batch")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    lines = ingest(a.go) if a.cmd == "ingest" else batch()
    print("\n".join(lines) if lines else "nothing new")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

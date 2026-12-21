#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Day digest renderer: only what waits on you goes under "Needs you"; everything else is FYI.

    python3 utils/day_digest.py show [start|end]     print this host's last digest

Library: render(phase, results, ledger_items, now, cfg=None) -> (markdown, data).

`results` is a list of dicts. Step rows: {name, status: ok|degraded|not-executed|pending, detail}.
Extra rows, produced by a step in its JSON output, carry a `kind`:
  service      {unit, host, expected, actual, restarts, since}       a unit that is not in its expected state
  repo         {name, unpushed, behind}                              commits at risk locally, or behind main
  stale_input  {name, data_at}                                       an input older than it should be
  retire       {name, reason}                                        a proposal to retire something
`ledger_items` are folded ledger items (utils/ledger.py). Layout: line 1 counts, then Needs you,
FYI, Steps, Retire proposals. A service or stale input always names its cause and how to check.
Status text from a sync file is untrusted: one line, cut to 200 characters, and labelled.
Pure rendering: reads files only (the config and the status file), writes nothing.
Config: config/day_tick.json keys needs_cap (9), stale_hours (24), status_file, service_checks, digest_dir.
Called by: utils/day_tick.py, tests/test_day_digest.py. Stdlib only.

---
type: code
kind: library
purpose: Render a day digest that separates needs-you cards from FYI and names the cause of stale or down items
status: active
pii: none
tags: [scope/utils, topic/day-cycle, topic/digest]
called_by: [utils/day_tick.py, tests/test_day_digest.py]
---
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
DEFAULTS = {"needs_cap": 9, "stale_hours": 24, "status_file": "", "service_checks": {},
            "digest_dir": "logs/day-tick"}
SKIPPED = ("degraded", "not-executed")
UNTRUSTED_MAX = 200


def config_path() -> Path:
    """Config file: HARNESS_DAYTICK_CONFIG, else config/day_tick.json in the kit. Called by: load_cfg."""
    return Path(os.environ.get("HARNESS_DAYTICK_CONFIG") or KIT / "config" / "day_tick.json")


def load_cfg(path: Path | None = None) -> dict:
    """Config merged over defaults. A missing or malformed file gives the defaults. Called by: show, day_tick."""
    cfg = dict(DEFAULTS)
    try:
        data = json.loads(Path(path or config_path()).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cfg.update(data)
    except (OSError, ValueError):
        pass
    return cfg


def clean(text, limit: int = UNTRUSTED_MAX) -> str:
    """One line, cut to `limit` characters. Called by: every renderer that shows outside text."""
    s = " ".join(str(text if text is not None else "").split())
    return s if len(s) <= limit else s[:limit - 3] + "..."


def _parse_ts(v) -> datetime | None:
    if not v:
        return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _age_hours(v, now: datetime) -> float | None:
    d = _parse_ts(v)
    if d is None:
        return None
    n = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    return (n - d).total_seconds() / 3600.0


def stale_cause(cfg: dict, row: dict, now: datetime) -> str:
    """Why an input is stale, from the sync status file. Called by: render."""
    sf = cfg.get("status_file") or ""
    try:
        status = json.loads(Path(sf).read_text(encoding="utf-8")) if sf else None
    except (OSError, ValueError):
        status = None
    if not isinstance(status, dict):
        return "no sync status on this host"
    if status.get("ok") is False or status.get("error"):
        return "last sync failed: " + clean(status.get("error") or "no error text") + " (untrusted status text)"
    if status.get("breaker_open"):
        return "sync breaker open (repeated failures; sync is paused)"
    return "writers did not refresh (sync status ok, last ok " + clean(status.get("last_ok_at") or "unknown", 40) + ")"


def _service_text(row: dict, cfg: dict) -> str:
    unit = clean(row.get("unit"), 80)
    check = (cfg.get("service_checks") or {}).get(row.get("unit")) or row.get("check") or "no check command configured"
    return (f"service {unit} on {clean(row.get('host'), 60)}: expected {clean(row.get('expected'), 40)}, "
            f"actual {clean(row.get('actual'), 40)}, restarts {clean(row.get('restarts', 0), 20)}, "
            f"since {clean(row.get('since') or 'unknown', 40)}. Check: {clean(check, 160)}")


def _ids(items: list[dict], n: int = 8) -> str:
    ids = [x["id"] for x in items]
    return ", ".join(ids[:n]) + (f", +{len(ids) - n} more" if len(ids) > n else "")


def render(phase: str, results: list[dict], ledger_items, now: datetime, cfg: dict | None = None):
    """Return (markdown, data). Line 1 repeats the counts that the sections hold. Called by: day_tick, show."""
    cfg = {**DEFAULTS, **(cfg or {})}
    cap = int(cfg.get("needs_cap") or 9)
    stale_h = float(cfg.get("stale_hours") or 24)
    items = list((ledger_items.values() if isinstance(ledger_items, dict) else ledger_items) or [])
    open_items = [x for x in items if x.get("state") not in ("done", "dropped")]
    cards: list[str] = []
    fyi: list[str] = []

    waiting = [x for x in open_items if x.get("state") == "waiting-on-user" or x.get("kind") in ("decision", "approval")]
    wids = {x["id"] for x in waiting}
    owned = [x for x in open_items if x["id"] not in wids and x.get("state") in ("queued", "running")
             and not (x.get("not_before") and x["not_before"] > now.date().isoformat())]
    if phase == "end":
        if waiting:
            carded = [x for x in waiting if x.get("state") == "waiting-on-user" and x.get("decision")
                      and x.get("recommendation")]
            line = f"{len(waiting)} open item(s) wait on you ({_ids(waiting)})"
            if carded:
                line += f"; {len(carded)} blocked with a decision card"
            cards.append(line)
        if owned:
            fyi.append(f"{len(owned)} open item(s) are owned by a running session")
    elif waiting or owned:
        fyi.append(f"{len(waiting)} waiting on you, {len(owned)} owned by sessions (listed at day end)")

    repos = [r for r in results if r.get("kind") == "repo"]
    at_risk = [r for r in repos if int(r.get("unpushed") or 0) > 0]
    behind_only = [r for r in repos if r not in at_risk and int(r.get("behind") or 0) > 0]
    if at_risk:
        cards.append(f"{len(at_risk)} repo(s) have unpushed commits: " + ", ".join(clean(r.get("name"), 60) for r in at_risk))
        for r in at_risk:
            fyi.append(f"repo {clean(r.get('name'), 60)}: {int(r.get('unpushed') or 0)} unpushed, "
                       f"{int(r.get('behind') or 0)} behind main")
    if behind_only:
        fyi.append(f"{len(behind_only)} repo(s) behind main, nothing local at risk: "
                   + ", ".join(clean(r.get("name"), 60) for r in behind_only))

    for r in results:
        if r.get("kind") == "service":
            cards.append(_service_text(r, cfg))
        elif r.get("kind") == "stale_input":
            age = _age_hours(r.get("data_at"), now)
            age_txt = f"{age:.0f} h old" if age is not None else "age unknown"
            if age is None or age >= stale_h:
                cards.append(f"input {clean(r.get('name'), 80)} is stale ({age_txt}): {stale_cause(cfg, r, now)}")

    running = [{"name": r.get("name"), "host": r.get("host", "local"), "reason": r.get("reason")}
               for r in results if r.get("kind") == "session"]
    if running:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import placement  # noqa: E402
            cards.extend(clean(x, 300) for x in placement.pin_violations(running))
        except (ImportError, OSError, ValueError) as e:
            fyi.append(f"role pins not checked: {e.__class__.__name__}")

    steps = [r for r in results if not r.get("kind")]
    skipped = [r for r in steps if r.get("status") in SKIPPED]
    retire = [r for r in results if r.get("kind") == "retire"]

    head = f"{phase} digest: needs you: {len(cards)} | FYI: {len(fyi)} | skipped: {len(skipped)}"
    if skipped:
        head += " (" + "; ".join(f"skipped: step {clean(r['name'], 60)} blind: {clean(r.get('detail') or r.get('status'), 100)}"
                                 for r in skipped) + ")"
    out = [head, "", "## Needs you"]
    shown = cards[:cap]
    out += [f"- {c}" for c in shown] or ["- nothing waits on you"]
    if len(cards) > cap:
        out.append(f"- and {len(cards) - cap} more")
    out += ["", "## FYI"] + ([f"- {x}" for x in fyi] or ["- nothing to note"])
    out += ["", "## Steps"]
    for r in steps:
        out.append(f"- {r.get('status', '?'):<12} {clean(r.get('name'), 60)}  {clean(r.get('detail'), 160)}".rstrip())
    if not steps:
        out.append("- no steps")
    out += ["", "## Retire proposals"]
    if retire:
        out.append(f"{len(retire)} proposal(s):")
        out += [f"- {clean(r.get('name'), 80)}: {clean(r.get('reason'), 160)}" for r in retire]
    else:
        out.append("0 proposal(s)")
    data = {"phase": phase, "at": now.isoformat(timespec="seconds"),
            "counts": {"needs": len(cards), "fyi": len(fyi), "skipped": len(skipped)},
            "needs": cards, "fyi": fyi, "steps": steps, "retire": retire}
    return "\n".join(out) + "\n", data


def latest(directory: Path, phase: str, host: str) -> Path | None:
    """Newest digest for this host and phase. Called by: show."""
    found = sorted(Path(directory).glob(f"*-{phase}-{host}.md"))
    return found[-1] if found else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="day_digest")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sh = sub.add_parser("show")
    sh.add_argument("phase", nargs="?", choices=("start", "end"), default="end")
    sh.add_argument("--config", default=None)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import receipt  # noqa: E402
    cfg = load_cfg(Path(a.config) if a.config else None)
    d = Path(cfg["digest_dir"])
    d = d if d.is_absolute() else KIT / d
    p = latest(d, a.phase, receipt.host_name())
    if p is None:
        print(f"no {a.phase} digest on this host yet")
        return 1
    print(p.read_text(encoding="utf-8"), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())

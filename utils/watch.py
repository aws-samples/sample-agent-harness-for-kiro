#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Fleet watch: record a compact fleet snapshot, run deterministic detectors, write an attention file.

Read-only and model-free: it reads the per-session status files (the same ones utils/attention.py
reads) and, when utils/host_metrics.py is present, this host's graded metrics. It records a compact
copy of each tick (ids, states and ages only: no titles, notes or reply text) in a rolling file so
thresholds can be tuned from data. It never sends, never types into a session, never changes a
session. Its only writes are three files under --work (default .harness/watch).

Detectors (thresholds in config/watch.json; the numbers shipped there are EXAMPLE values, tune them):
  stalled            state working, hook age and idle time both past stall_s            (inferred)
  mid-turn-too-long  working for more than long_s in a row while the hook is still fresh (verified)
  awaiting-human     state waiting (or awaiting-approval) for at least await_s           (inferred)
  host-pressure      host grade red now, or amber for amber_ticks ticks in a row         (verified)
  source-dark        a source not answering for dark_ticks ticks in a row                (verified)
  watch-unhealthy    error_count or more watcher errors inside error_window_s            (verified)
Each item carries a stable first_seen that is dropped when the condition clears. A condition the
watcher cannot read (unknown host grade) never raises an item and never clears a streak.

Usage:
  python3 utils/watch.py tick [--status-dir DIR] [--work DIR] [--config FILE]
  python3 utils/watch.py show [--work DIR]
tick exits 0 when the tick completed and 1 when it failed (the failure is also counted by the
watch-unhealthy detector). utils/attention.py ranks the output next to the status files.
Stdlib only.
Called by: utils/attention.py (reads the output), tests/test_watch.py, docs/ORCHESTRATION.md

---
type: code
kind: script
purpose: Record compact fleet snapshots and detect stalled, too-long, waiting, host-pressure and dark-source conditions
status: active
date: 2026-12-07
pii: none
tags: [scope/utils, topic/fleet, topic/attention]
called_by: [utils/attention.py, tests/test_watch.py]
---
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

CONFIG = HERE.parent / "config" / "watch.json"
DEFAULT_WORK = Path(".harness/watch")
DEFAULT_STATUS = Path(".harness/status")
NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")
STATES = {"working", "waiting", "awaiting-approval", "blocked", "idle", "done"}
WAITING = {"waiting", "awaiting-approval"}
LEVELS = {"green", "amber", "red", "unknown"}
# Example thresholds, in seconds or ticks. Provisional: tune them from your own recorded snapshots.
DEFAULTS = {"stall_s": 1200, "long_s": 2700, "await_s": 900, "fresh_s": 120, "amber_ticks": 3, "dark_ticks": 3,
            "error_count": 5, "error_window_s": 900, "keep_s": 7 * 86400, "max_bytes": 2_000_000}


class WatchError(Exception):
    pass


def load_thresholds(path: Path = CONFIG) -> dict:
    """DEFAULTS with config/watch.json "thresholds" applied. A bad value raises WatchError (never silently ignored)."""
    out = dict(DEFAULTS)
    if not path.exists():
        return out
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        raise WatchError(f"cannot read {path.name}: {type(e).__name__}") from e
    over = data.get("thresholds", {}) if isinstance(data, dict) else None
    if not isinstance(over, dict):
        raise WatchError(f"{path.name}: 'thresholds' must be an object")
    for k, v in over.items():
        if k not in DEFAULTS:
            raise WatchError(f"{path.name}: unknown threshold {k!r}")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise WatchError(f"{path.name}: threshold {k!r} must be a positive number")
        out[k] = v
    return out


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _rows(snap, key: str) -> list[dict]:
    rows = snap.get(key) if isinstance(snap, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def compact(snap: dict, now: float) -> dict:
    """The recorded form of a snapshot. Keeps ids, states and ages only: titles, notes and any other
    free text are dropped, and a name that is not a plain identifier is replaced by "?"."""
    sessions = []
    for r in _rows(snap, "sessions"):
        name = str(r.get("name") or r.get("session") or "")
        name = name if NAME_RE.fullmatch(name) else "?"
        sid = str(r.get("sid") or name)
        sid = sid if NAME_RE.fullmatch(sid) else name
        state = str(r.get("state", "")).strip().lower()
        sessions.append({"sid": sid, "name": name, "state": state if state in STATES else "unknown",
                         "state_age_s": _num(r.get("state_age_s")), "idle_s": _num(r.get("idle_s"))})
    hosts = [{"host": str(h.get("host")) if NAME_RE.fullmatch(str(h.get("host", ""))) else "?",
              "level": h.get("level") if h.get("level") in LEVELS else "unknown", "mem_pct": _num(h.get("mem_pct"))}
             for h in _rows(snap, "hosts")]
    sources = [{"name": str(s.get("name")) if NAME_RE.fullmatch(str(s.get("name", ""))) else "?", "ok": bool(s.get("ok"))}
               for s in _rows(snap, "sources")]
    return {"ts": now, "sessions": sessions, "hosts": hosts, "sources": sources}


def record(rec: dict, path: Path, keep_s: float, max_bytes: int) -> None:
    """Append one record (mode 0600). Then drop lines older than keep_s and unreadable lines; if the file is
    still over max_bytes drop the oldest lines until it fits. Rewrites atomically and only when needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
    lines = path.read_text(errors="replace").splitlines()
    cut = rec["ts"] - keep_s
    keep = []
    for ln in lines:
        try:
            if float(json.loads(ln).get("ts", 0)) >= cut:
                keep.append(ln)
        except (ValueError, TypeError, AttributeError):
            continue
    while keep and sum(len(x) + 1 for x in keep) > max_bytes:
        keep.pop(0)
    if len(keep) != len(lines) or any(a != b for a, b in zip(keep, lines)):
        tmp = path.with_name(path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write("".join(x + "\n" for x in keep))
        os.replace(tmp, path)


def _norm_state(st) -> dict:
    """A carried state with the right shape; anything else starts fresh."""
    st = st if isinstance(st, dict) else {}
    for k in ("first_seen", "working_since", "streak"):
        if not isinstance(st.get(k), dict):
            st[k] = {}
        st[k] = {str(a): b for a, b in st[k].items() if isinstance(b, (int, float)) and not isinstance(b, bool) and math.isfinite(b)}
    return st


def _item(kind: str, key: str, sev: str, evidence: str, conf: str, st: dict, now: float, session: str = "") -> dict:
    first = st["first_seen"].setdefault(key, now)
    return {"id": key, "kind": kind, "session": session, "severity": sev, "evidence": evidence,
            "confidence": conf, "first_seen": first, "age_s": round(max(now - first, 0), 1)}


def detect(rec: dict, st: dict, now: float, th: dict | None = None, errors: int = 0) -> list[dict]:
    """Detectors over one compact record plus the carried state st (streaks, working_since, first_seen).
    Pure apart from st, which it updates in place. Returns the items that hold right now."""
    T = {**DEFAULTS, **(th or {})}
    _norm_state(st)
    out: list[dict] = []
    since, live = st["working_since"], set()
    for s in rec["sessions"]:
        sid, label = s["sid"], s["name"]
        live.add(sid)
        age, idle = s.get("state_age_s"), s.get("idle_s")
        if s["state"] == "working":
            t0 = since.setdefault(sid, now)
            mins = int((now - t0) / 60)
            if age is not None and 0 <= age < T["fresh_s"] and now - t0 > T["long_s"]:
                out.append(_item("mid-turn-too-long", f"long:{sid}", "review", f"working {mins} min, hook fresh",
                                 "verified", st, now, label))
            if age is not None and age > T["stall_s"] and idle is not None and idle > T["stall_s"]:
                out.append(_item("stalled", f"stall:{sid}", "review",
                                 f"working but hook {int(age / 60)} min old, idle {int(idle / 60)} min", "inferred", st, now, label))
        else:
            since.pop(sid, None)
        if s["state"] in WAITING and age is not None and age >= T["await_s"]:
            out.append(_item("awaiting-human", f"await:{sid}", "review", f"waiting for a person {int(age / 60)} min",
                             "inferred", st, now, label))
    for sid in [k for k in since if k not in live]:
        since.pop(sid)
    streak = st["streak"]
    seen_streaks = set()
    for h in rec["hosts"]:
        k = f"host:{h['host']}"
        seen_streaks.add(k)
        if h["level"] == "amber":
            streak[k] = streak.get(k, 0) + 1
        elif h["level"] in ("green", "red"):
            streak[k] = 0
        # "unknown" keeps the streak as it is: not readable is neither recovery nor pressure
        if h["level"] == "red":
            out.append(_item("host-pressure", k, "act", f"{h['host']} red, memory {h.get('mem_pct')}%", "verified", st, now))
        elif streak.get(k, 0) >= T["amber_ticks"]:
            out.append(_item("host-pressure", k, "review", f"{h['host']} amber for {int(streak[k])} ticks", "verified", st, now))
    for s in rec["sources"]:
        k = f"dark:{s['name']}"
        seen_streaks.add(k)
        streak[k] = 0 if s["ok"] else streak.get(k, 0) + 1
        if streak[k] >= T["dark_ticks"]:
            out.append(_item("source-dark", k, "review", f"{s['name']} not answering for {int(streak[k])} ticks", "verified", st, now))
    for k in [k for k in streak if k not in seen_streaks]:
        streak.pop(k)
    if errors >= T["error_count"]:
        out.append(_item("watch-unhealthy", "watch:errors", "act",
                         f"{errors} watcher errors in the last {int(T['error_window_s'] // 60)} min", "verified", st, now))
    active = {i["id"] for i in out}
    for k in [k for k in st["first_seen"] if k not in active]:
        st["first_seen"].pop(k)
    return out


def snapshot(status_dir: Path, now: float) -> dict:
    """Build a snapshot from the status files plus (when utils/host_metrics.py is present) this host's grade."""
    import attention  # same directory; the status file format is defined there
    sessions = []
    ok = status_dir.is_dir()
    for r in attention.load(status_dir) if ok else []:
        t = attention.parse_time(r.get("updated"))
        sessions.append({"sid": r.get("session"), "name": r.get("session"), "state": r.get("state"),
                         "state_age_s": None if t is None else now - t, "idle_s": _num(r.get("idle_s"))})
    snap = {"sessions": sessions, "hosts": [], "sources": [{"name": "status-dir", "ok": ok}]}
    try:
        import host_metrics
        m = host_metrics.probe()
        g = host_metrics.grade(m, host_metrics.load_limits())
        snap["hosts"].append({"host": m.get("host") or "local", "level": g["level"], "mem_pct": m.get("mem_pct")})
    except Exception:  # noqa: BLE001 - host metrics are optional; their absence is not a watcher error
        pass
    return snap


def _write_json(path: Path, data) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(data, fh)
    os.replace(tmp, path)


def _error_log(work: Path, now: float, window_s: float, add: bool = False) -> int:
    """Count (and optionally add) watcher errors inside the window. The log holds timestamps only."""
    p, ts = work / "errors.json", []
    try:
        ts = [t for t in json.loads(p.read_text()) if isinstance(t, (int, float)) and not isinstance(t, bool)]
    except (OSError, ValueError, TypeError):
        ts = []
    ts = [t for t in ts if 0 <= now - t <= window_s] + ([now] if add else [])
    if add or ts:
        try:
            work.mkdir(parents=True, exist_ok=True)
            _write_json(p, ts[-200:])
        except OSError:
            pass
    return len(ts)


def tick(now: float | None = None, snap: dict | None = None, work: Path = DEFAULT_WORK,
         status_dir: Path = DEFAULT_STATUS, config: Path = CONFIG) -> dict:
    """One pass: snapshot, record, detect, write attention.json. Never raises; a failure is counted and returned."""
    now = time.time() if now is None else now
    try:
        th = load_thresholds(config)
        work.mkdir(parents=True, exist_ok=True)
        rec = compact(snap if snap is not None else snapshot(status_dir, now), now)
        record(rec, work / "snapshots.jsonl", th["keep_s"], int(th["max_bytes"]))
        try:
            st = _norm_state(json.loads((work / "state.json").read_text()))
        except (OSError, ValueError):
            st = _norm_state({})  # a missing or corrupt state file starts fresh
        items = detect(rec, st, now, th, _error_log(work, now, th["error_window_s"]))
        _write_json(work / "state.json", st)
        _write_json(work / "attention.json", {"v": 1, "generated_at": now, "items": items, "sources": rec["sources"]})
        return {"outcome": "ok", "items": len(items), "sessions": len(rec["sessions"])}
    except Exception as exc:  # noqa: BLE001 - the watcher reports, it never crashes its caller
        _error_log(work, now, DEFAULTS["error_window_s"], add=True)
        return {"outcome": "error", "error": type(exc).__name__}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="read-only fleet watch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--status-dir", default=str(DEFAULT_STATUS))
    t.add_argument("--work", default=str(DEFAULT_WORK))
    t.add_argument("--config", default=str(CONFIG))
    s = sub.add_parser("show")
    s.add_argument("--work", default=str(DEFAULT_WORK))
    a = ap.parse_args(argv)
    if a.cmd == "tick":
        res = tick(work=Path(a.work), status_dir=Path(a.status_dir), config=Path(a.config))
        print(json.dumps(res))
        return 0 if res["outcome"] == "ok" else 1
    try:
        att = json.loads((Path(a.work) / "attention.json").read_text())
        items = att["items"]
    except (OSError, ValueError, KeyError, TypeError):
        print("watch: no readable attention.json", file=sys.stderr)
        return 2
    for i in items:
        print(f"{i.get('kind')}\t{i.get('session') or i.get('id')}\t{i.get('confidence')}\t{i.get('evidence')}")
    if not items:
        print("nothing flagged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

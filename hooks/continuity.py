#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""SessionStart / PreCompact / PostCompact: keep the open asks alive across a context compaction.

Before a compaction (PreCompact) it saves the open asks from the work ledger (utils/ledger.py) and a
little state (session id, working directory, git branch, reason) to a small private file, and asks
that the asks be kept in the summary. After it (PostCompact), and at SessionStart, it prints a short
re-injection text so the agent resumes where it was. Kiro adds a hook's stdout to the context for
these three events; the text is capped by `budget_chars`.

Modes (config/continuity.json, env HARNESS_CONTINUITY overrides): off | shadow | active.
  shadow (default)  prints NOTHING and writes no snapshot; it only logs what it would have done to
                    logs/continuity.jsonl. Switch to active once the log looks right.
  active            writes the snapshot (PreCompact) and prints the text.
It always exits 0 and never blocks: cancelling a compaction risks a context overflow, so this hook
has no exit-2 path. A bad config, an unreadable ledger, a malformed event or a crash all mean
"print nothing". If the ledger cannot be read the text says so and falls back to the last snapshot.

Snapshot: <HARNESS_HOME>/.harness/continuity/<session>.json (0600). It holds ledger titles, so keep
it out of git and out of backups you share. It is memory for the agent, not an audit record.
Live check: on Kiro CLI 3.9.0 PreCompact and PostCompact fired in a real session (SessionStart in a headless probe) and the stdout of the hook
reached the model as a hook instruction (the author's own session log). Payload fields used: session_id,
hook_event_name, cwd, reason.
Called by: .kiro/hooks/continuity.json (installed by the assistant profile; the coder profile lists it as disabled), tests/test_continuity.py.

---
type: code
kind: hook
purpose: Save open ledger asks before a compaction and re-inject them after it and at session start, shadow by default
status: active
pii: none
tags: [scope/hooks, topic/continuity, topic/ledger]
---
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402

NAME = "continuity"
CFG = "config/continuity.json"
MODES = ("off", "shadow", "active")
EVENTS = {"sessionstart": "session-start", "precompact": "pre-compact", "postcompact": "post-compact"}
HEADS = {"session-start": "Session start", "pre-compact": "Before compaction", "post-compact": "After compaction"}
OPEN_STATES = ("queued", "running", "waiting-on-user")
DEFAULTS = {"mode": "shadow", "budget_chars": 3000, "items_max": 5, "item_chars": 110}


def load_cfg() -> dict:
    """Config with safe defaults. Any read or shape error means shadow. Called by: handle."""
    cfg = dict(DEFAULTS)
    try:
        data = ev.load_json_config(CFG, {})
        if isinstance(data, dict):
            for k in ("budget_chars", "items_max", "item_chars"):
                if isinstance(data.get(k), int) and not isinstance(data.get(k), bool) and data[k] > 0:
                    cfg[k] = data[k]
            if data.get("mode") in MODES:
                cfg["mode"] = data["mode"]
    except Exception:  # noqa: BLE001 - a broken config must not become "active"
        pass
    env = os.environ.get("HARNESS_CONTINUITY", "").strip().lower()
    if env in MODES:
        cfg["mode"] = env
    return cfg


def _safe(text: str, n: int) -> str:
    """One line, control characters removed, capped. Called by: build."""
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(text)).strip()[:n]


def snap_path(home: Path, sid: str) -> Path:
    """Snapshot file for a session; the id is reduced to safe characters. Called by: save, load_snapshot."""
    return home / ".harness" / "continuity" / (re.sub(r"[^A-Za-z0-9_.-]", "_", sid or "unknown")[:80] + ".json")


def open_items(home: Path, ledger_dir: Path | None = None) -> tuple[list[dict], str]:
    """Open ledger items (needs-first order) and a note when the ledger could not be read. Called by: handle."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the kit's own utils/, not HARNESS_HOME's
        from utils import ledger
        its = ledger.items(ledger_dir)
        live = [x for x in its.values() if x["state"] in OPEN_STATES]
        order = {id(x): i for i, x in enumerate(ledger.needs(its, limit=10**6))}
        live.sort(key=lambda x: (order.get(id(x), 10**6), x["created"], x["id"]))
        return live, ""
    except Exception as exc:  # noqa: BLE001 - degrade and say so
        return [], f"ledger unreadable ({type(exc).__name__})"


def _branch(cwd: str) -> str:
    try:
        head = (Path(cwd) / ".git" / "HEAD").read_text(encoding="utf-8").strip()
        return head.split("refs/heads/", 1)[1] if "refs/heads/" in head else head[:12]
    except (OSError, IndexError):
        return ""


def load_snapshot(home: Path, sid: str) -> dict:
    """The last saved snapshot or {}. Called by: handle."""
    try:
        d = json.loads(snap_path(home, sid).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def build(kind: str, sid: str, items: list[dict], note: str, snap: dict, cfg: dict) -> str:
    """The text for one event, within the char budget. Called by: handle."""
    lines = [f"[continuity] {HEADS[kind]}, session {_safe(sid, 60) or 'unknown'}"]
    shown = items
    if note and snap.get("items"):
        shown = snap["items"]
        lines.append(f"{note}; showing the last snapshot ({_safe(snap.get('ts', '?'), 30)})")
    elif note:
        lines.append(note)
    if kind == "pre-compact":
        lines.append("Keep these open asks in the summary:" if shown else "No open asks in the ledger.")
    elif shown:
        lines.append(f"Open asks ({len(shown)}). Each ends done, parked or blocked. Resume them:")
    for x in shown[: cfg["items_max"]]:
        lines.append(f"- {_safe(x.get('id', '?'), 20)} [{_safe(x.get('state', '?'), 20)}] {_safe(x.get('title', ''), cfg['item_chars'])}")
    if len(shown) > cfg["items_max"]:
        lines.append(f"- ... {len(shown) - cfg['items_max']} more: run utils/ledger.py needs")
    text = "\n".join(lines)
    cap = cfg["budget_chars"]
    return text if len(text) <= cap else text[: max(cap - 12, 0)].rstrip() + "\n[truncated]"


def save(home: Path, sid: str, cwd: str, reason: str, items: list[dict]) -> Path:
    """Write the snapshot, 0600. Called by: handle (active PreCompact only)."""
    p = snap_path(home, sid)
    ev.write_private(p, json.dumps({
        "sid": sid, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "cwd": cwd, "branch": _branch(cwd), "reason": reason,
        "items": [{k: x.get(k, "") for k in ("id", "title", "state", "created")} for x in items]}, indent=1))
    return p


def log(home: Path, rec: dict) -> None:
    """One line to logs/continuity.jsonl. Never raises. Called by: handle."""
    try:
        with ev.open_private_append(ev.logs_dir() / "continuity.jsonl") as fh:
            fh.write(json.dumps(rec) + "\n")
    except Exception:  # noqa: BLE001
        pass


def handle(raw: dict, home: Path | None = None, ledger_dir: Path | None = None) -> str:
    """Run one event dict and return the text to print ('' for shadow, off, unknown event or any error).
    Called by: run, tests."""
    try:
        home = home or ev.harness_home()
        kind = EVENTS.get(re.sub(r"[^a-z]", "", str(raw.get("hook_event_name") or raw.get("hookEventName") or "").lower()))
        if kind is None:
            return ""
        cfg = load_cfg()
        if cfg["mode"] == "off":
            return ""
        sid = str(raw.get("session_id") or raw.get("sessionId") or "")
        cwd = str(raw.get("cwd") or os.getcwd())
        reason = _safe(raw.get("reason", ""), 40)
        items, note = open_items(home, ledger_dir)
        text = build(kind, sid, items, note, load_snapshot(home, sid) if note else {}, cfg)
        saved = ""
        if kind == "pre-compact" and cfg["mode"] == "active" and not note:
            saved = str(save(home, sid, cwd, reason, items))
        log(home, {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": kind, "sid": _safe(sid, 60), "mode": cfg["mode"],
                   "chars": len(text), "items": len(items), "snapshot": saved or ("would-save" if kind == "pre-compact" else ""),
                   "printed": cfg["mode"] == "active", "note": note})
        return text if cfg["mode"] == "active" else ""
    except Exception:  # noqa: BLE001 - this hook never disturbs a turn
        return ""


def run(e: ev.Event):
    return handle(e.raw) or None


if __name__ == "__main__":
    ev.run_observer(NAME, run, stdout=True)

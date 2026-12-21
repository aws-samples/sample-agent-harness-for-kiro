#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Done review: which live sessions look finished? Proposals only, never retires.

  done_review.py [--json]     table: # | session | type | verdict | evidence | how to retire
Exit 0.

Each session gets DONE, PARKED, BLOCKED-ON-HUMAN or ACTIVE. What "done" means differs by kind of work,
so the definition lives in config/session-done.json: `types` (type -> {done, check, never_retire}) and
`tabs` (type -> session-name prefixes; first match wins; unlisted names are type `unknown`). A prefix
matches the name exactly or followed by `-`, ` ` or `_`, case-insensitive, ignoring a `RET: ` prefix.

Rules: never DONE for an unknown type, a never_retire type, a working or approval-waiting session, or a
session with an open ledger item naming it (a word match, flagged "weak link"). The verdict comes from the
first non-empty line of the session's status file (<status_dir>/status-<name>.md): an optional `NAME:`
prefix of up to 25 characters, then READY TO RETIRE, BLOCKED-ON-HUMAN, BLOCKED, PARKED or DONE at the
start of the line. BLOCKED alone counts as BLOCKED-ON-HUMAN only when the line also names the human
(`human_words`); otherwise ACTIVE. A later mention of "done" gives no verdict. DONE also needs the
session idle (say's <name>.status file). Remote sessions (`remote_sessions`) are read through
`remote_pull_cmd` (argv printing files joined by `=== name` lines); a failed pull gives ACTIVE with
"remote unreadable". Read-only: status text is untrusted and shown cut to 120 characters.
Config: config/session-done.json (HARNESS_CONFIG_DIR overrides the directory).
Called by: the day-end tick, tests/test_done_review.py. Stdlib only.

---
type: code
kind: cli
purpose: Propose DONE, PARKED, BLOCKED-ON-HUMAN or ACTIVE per live session from per-type definitions of done
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/retire]
---
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402
import ledger  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
_DEFAULT = {"types": {}, "tabs": {}, "status_dir": "status", "remote_sessions": [], "remote_pull_cmd": [],
            "human_words": ["human", "operator", "user"]}
_VERDICT = re.compile(r"^(?:[^:\n]{1,25}:\s*)?(READY TO RETIRE|BLOCKED-ON-HUMAN|BLOCKED|PARKED|DONE)(?![\w-])(.*)$")
VERDICTS = ("DONE", "PARKED", "BLOCKED-ON-HUMAN", "ACTIVE")


def config() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "session-done.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def type_of(name: str, cfg: dict) -> str:
    n = name[5:] if name.startswith("RET: ") else name
    n = n.lower()
    for typ, prefixes in cfg.get("tabs", {}).items():
        for p in prefixes:
            p = str(p).lower()
            if n == p or any(n.startswith(p + sep) for sep in ("-", " ", "_")):
                return typ
    return "unknown"


def parse_status_line(text: str, human_words: list[str]) -> tuple[str, str]:
    """(verdict or '', first line). The verdict only counts at the start of the first non-empty line."""
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    m = _VERDICT.match(first)
    if not m:
        return "", first
    word, rest = m.group(1), m.group(2)
    if word in ("READY TO RETIRE", "DONE"):
        return "DONE", first
    if word == "PARKED":
        return "PARKED", first
    if word == "BLOCKED-ON-HUMAN":
        return "BLOCKED-ON-HUMAN", first
    named = any(re.search(r"\b" + re.escape(w) + r"\b", rest, re.IGNORECASE) for w in human_words)
    return ("BLOCKED-ON-HUMAN" if named else ""), first


class Sources:
    """Where the facts come from. Replaced by a fake in tests."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self._remote: dict[str, str] | None = None
        self.remote_ok = True

    def _dir(self) -> Path:
        d = Path(self.cfg.get("status_dir") or "status")
        return d if d.is_absolute() else ROOT / d

    def sessions(self) -> list[tuple[str, bool]]:
        """(name, is_remote) for live sessions: tmux sessions plus configured remote ones."""
        out: list[tuple[str, bool]] = []
        try:
            import fleet
            out += [(n, False) for n in fleet.sessions(fleet.config())]
        except Exception:  # noqa: BLE001
            pass
        out += [(str(n), True) for n in self.cfg.get("remote_sessions", [])]
        return out

    def state(self, name: str) -> str:
        try:
            import say
            sdir = Path(say.config()["status_dir"])
            sdir = sdir if sdir.is_absolute() else ROOT / sdir
            return (sdir / f"{name}.status").read_text().strip().splitlines()[0].strip().lower()
        except (OSError, IndexError, Exception):  # noqa: BLE001
            return "unknown"

    def status_text(self, name: str, remote: bool) -> tuple[str, str | None]:
        """(label for evidence, text or None when unreadable)."""
        label = f"status-{name}.md"
        if remote:
            if self._remote is None:
                self._remote = {}
                argv = [str(x) for x in self.cfg.get("remote_pull_cmd") or []]
                try:
                    if not argv:
                        raise OSError("no remote_pull_cmd")
                    r = argv_guard.run(argv, capture_output=True, text=True, timeout=60,
                                       stdin=subprocess.DEVNULL)
                    if r.returncode != 0:
                        raise OSError("pull failed")
                    parts = re.split(r"(?m)^=== *(.+?) *$", r.stdout)
                    for i in range(1, len(parts) - 1, 2):
                        self._remote[re.sub(r"^status-|\.md$", "", parts[i].strip())] = parts[i + 1]
                except (OSError, subprocess.SubprocessError):
                    self.remote_ok = False
            return label, (self._remote.get(name) if self.remote_ok else None)
        try:
            return label, (self._dir() / label).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return label, None

    def items(self) -> list[dict]:
        return [x for x in ledger.items().values() if x["state"] not in ledger.TERMINAL]


def review(cfg: dict | None = None, src=None) -> list[dict]:
    cfg = cfg or config()
    src = src or Sources(cfg)
    items = src.items()
    rows = []
    for name, remote in src.sessions():
        typ = type_of(name, cfg)
        tcfg = cfg.get("types", {}).get(typ, {}) if typ != "unknown" else {}
        label, text = src.status_text(name, remote)
        state = src.state(name) if not remote else "unknown"
        row = {"session": name, "type": typ, "verdict": "ACTIVE", "evidence": "", "retire": ""}
        if text is None:
            row["evidence"] = "remote unreadable" if remote else f"{label} unreadable"
            rows.append(row)
            continue
        said, first = parse_status_line(text, cfg.get("human_words", []))
        cut = "".join(c for c in first if c.isprintable())[:120]
        ev = f"{label}:1 {cut!r}" if first else f"{label} is empty"
        pat = re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", re.IGNORECASE)
        linked = [x for x in items if any(pat.search(str(x.get(k, ""))) for k in ("title", "xref", "source"))]
        verdict = said or "ACTIVE"
        if verdict == "DONE":
            why = []
            if typ == "unknown":
                why.append("type unknown")
            if tcfg.get("never_retire"):
                why.append(f"type {typ} is never retired")
            if remote:
                state_ok = True  # remote working state is not visible; the status line is all there is
            else:
                state_ok = state == "idle"
                if not state_ok:
                    why.append(f"session is {state}, not idle")
            if linked:
                why.append("open item " + ", ".join(x["id"] for x in linked) + " (weak link)")
            if why:
                verdict = "ACTIVE"
                ev += "; not done: " + "; ".join(why)
            else:
                row["retire"] = f"retire.py {name}"
        elif not remote and state == "waiting-approval" and verdict == "ACTIVE":
            verdict = "BLOCKED-ON-HUMAN"
            ev += "; waiting for approval"
        row.update(verdict=verdict, evidence=ev)
        rows.append(row)
    return rows


def render(rows: list[dict]) -> list[str]:
    out = ["# | session | type | verdict | evidence | how to retire"]
    for n, r in enumerate(rows, 1):
        out.append(f"{n} | {r['session']} | {r['type']} | {r['verdict']} | {r['evidence']} | {r['retire'] or '-'}")
    counts = {v: sum(1 for r in rows if r["verdict"] == v) for v in VERDICTS}
    out.append(", ".join(f"{v} {c}" for v, c in counts.items()) + f" (total {len(rows)})")
    for r in rows:
        if r["retire"]:
            out.append(f"to retire (text only, needs --go): {r['retire']}")
    return out


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    rows = review()
    print(json.dumps(rows, indent=2) if "--json" in argv else "\n".join(render(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

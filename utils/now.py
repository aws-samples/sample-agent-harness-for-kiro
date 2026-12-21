#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""now.md: the one-screen view for a control (master) session.

    python3 utils/now.py write     rebuild .harness/now.md and print its path
    python3 utils/now.py show      print it (rebuilds first when missing)

Top block: at most 5 numbered "needs you" lines, taken from the work ledger (utils/ledger.py)
items that wait on the user. Each line carries the question, the recommendation and the exact words
to type back (config/now.json "type_template"). Below it: ONE line per session, read from the first
line of each status file in the status directory (default .harness/status/<name>.md; the session's
own agent writes that line), sorted blocked, active, parked, done, other. With
"include_fleet_sessions": true, tmux sessions known to utils/fleet.py that have no status file are
listed as "no status". The whole file is capped at max_lines (default 40, hard ceiling 60) lines;
overflow collapses into one "+N more" line. The write is atomic (temp file, then rename), mode 0600.

Fails loud: if the ledger cannot be read the top block says "needs NOT READ: <reason>" instead of
"nothing waits on you". Status and ledger text is untrusted: control characters are stripped and
each line is cut to line_width. Nothing here sends, types or changes any other file.
Root: HARNESS_HOME, else the kit root. Config: config/now.json (defaults apply if unreadable).
Called by: smoke.py (check "now"), README "One session to run them all", tests/test_now.py.
Stdlib only.

---
type: code
kind: cli
purpose: Write a one-screen needs-you plus one-line-per-session view for a control session
status: active
pii: none
tags: [scope/utils, topic/master-session, topic/ledger]
---
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
DEFAULTS = {"max_needs": 5, "max_lines": 40, "line_width": 110, "status_dir": ".harness/status",
            "out": ".harness/now.md", "include_fleet_sessions": False, "type_template": "{id} {answer}"}
HARD_NEEDS, HARD_LINES = 5, 60
ORDER = ("BLOCKED", "ACTIVE", "PARKED", "DONE", "OTHER")
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_NAME = re.compile(r"^[A-Za-z0-9._-]{1,48}$")


def config() -> dict:
    """Config with defaults; a bad file or bad value falls back to the default. Called by: render."""
    cfg = dict(DEFAULTS)
    try:
        loaded = json.loads((ROOT / "config" / "now.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update({k: v for k, v in loaded.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
    except (OSError, ValueError):
        pass
    cfg["max_needs"] = max(0, min(cfg["max_needs"], HARD_NEEDS))
    cfg["max_lines"] = max(10, min(cfg["max_lines"], HARD_LINES))
    cfg["line_width"] = max(40, min(cfg["line_width"], 200))
    return cfg


def clean(text, width: int) -> str:
    """One line: control characters and newlines removed, whitespace collapsed, cut to width. Called by: every line."""
    s = re.sub(r"\s+", " ", _CTRL.sub(" ", str(text))).strip()
    return s if len(s) <= width else s[: width - 3] + "..."


def classify(line: str) -> str:
    """Bucket a status line. Called by: sessions."""
    u = line.upper()
    if any(w in u for w in ("BLOCKED", "WAITING ON ME", "NEEDS YOU", "NEEDS-HUMAN")):
        return "BLOCKED"
    if "PARKED" in u:
        return "PARKED"
    if re.search(r"\bDONE\b", u) and "NOT DONE" not in u:
        return "DONE"
    if any(w in u for w in ("RUNNING", "BUILDING", "IN PROGRESS", "ACTIVE", "WORKING")):
        return "ACTIVE"
    return "OTHER"


def needs_lines(cfg: dict, d: Path | None = None) -> list[str]:
    """Numbered needs-you lines (at most max_needs) or one NOT READ line. Called by: render."""
    w = cfg["line_width"]
    try:
        its = ledger.items(d)
    except (OSError, ValueError) as e:
        return [f"needs NOT READ: {type(e).__name__}"]
    waiting = [x for x in its.values() if x["state"] == "waiting-on-user"]
    waiting.sort(key=lambda x: (x["created"], x["id"]))
    out = []
    for x in waiting[: cfg["max_needs"]]:
        typed = cfg["type_template"].format(id=x["id"], answer="yes")
        q = x["decision"] or x["title"]
        out.append(clean(f"{len(out) + 1}. {x['id']} {q} | rec: {x['recommendation'] or '(none)'} | type: \"{typed}\" or \"{x['id']} <your answer>\"", w + 40))
    extra = len(waiting) - len(out)
    if extra > 0:
        out.append(f"(+{extra} more waiting: python3 utils/ledger.py needs)")
    return out


def sessions(cfg: dict, status_dir: Path | None = None) -> list[tuple[str, str, str]]:
    """(bucket, name, first status line) per status file, plus optional fleet sessions. Called by: render."""
    sd = status_dir or ROOT / cfg["status_dir"]
    rows, seen = [], set()
    for p in sorted(sd.glob("*.md")) if sd.is_dir() else []:
        if not _NAME.match(p.stem):
            continue
        try:
            first = next((ln for ln in p.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()), "")
        except OSError:
            first = "status NOT READ"
        first = clean(first, cfg["line_width"]) or "(empty status)"
        seen.add(p.stem)
        rows.append((classify(first), p.stem, first))
    if cfg["include_fleet_sessions"]:
        try:
            import fleet
            for n in fleet.sessions(fleet.config()):
                if n not in seen:
                    rows.append(("OTHER", n, "no status"))
        except Exception as e:  # noqa: BLE001 - a missing tmux must not break the view
            rows.append(("OTHER", "(fleet)", f"NOT READ: {type(e).__name__}"))
    return sorted(rows, key=lambda r: (ORDER.index(r[0]), r[1].lower()))


def render(now: float | None = None, d: Path | None = None, status_dir: Path | None = None) -> str:
    """The now.md text, at most max_lines lines. Called by: write."""
    cfg = config()
    top = needs_lines(cfg, d) or ["nothing waits on you"]
    head = [f"# now  {time.strftime('%Y-%m-%d %H:%M', time.localtime(now or time.time()))}", "", "## Needs you"] + top + [""]
    rows = sessions(cfg, status_dir)
    counts = "  ".join(f"{b} {sum(1 for r in rows if r[0] == b)}" for b in ORDER if any(r[0] == b for r in rows))
    head.append("## Sessions" + (f"  {counts}" if counts else "  none"))
    room = cfg["max_lines"] - len(head)
    body = [f"- {b[:5]:<5} {n:<14} {s}" for b, n, s in rows]
    if len(body) > room:
        keep = max(room - 1, 0)
        body = body[:keep] + [f"- (+{len(rows) - keep} more sessions)"]
    lines = (head + body)[: cfg["max_lines"]]
    return "\n".join(lines) + "\n"


def write(path: Path | None = None, **kw) -> Path:
    """Atomic write of now.md (mode 0600). Called by: main."""
    out = path or ROOT / config()["out"]
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + f".{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(render(**kw))
        os.replace(tmp, out)
    finally:
        if tmp.exists():
            tmp.unlink()
    return out


def main(argv: list[str]) -> int:
    """CLI. Called by: __main__, smoke.py."""
    if not argv or argv[0] not in ("write", "show"):
        print("usage: now.py write | show")
        return 2
    try:
        out = write() if argv[0] == "write" or not (ROOT / config()["out"]).exists() else ROOT / config()["out"]
        print(out if argv[0] == "write" else out.read_text(encoding="utf-8"), end="" if argv[0] == "show" else "\n")
    except OSError as e:
        print(f"now: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Hook flight recorder: one JSON line per hook run, so "did the gate run?" has an answer.

Each record: timestamp, event, hook name, kind (gate or observer), tool name, a redacted
input summary, exit code, a decision word, duration and redacted stderr. Files are
``<log dir>/hooks/audit-YYYY-MM-DD.jsonl`` (mode 0600) and are deleted after 7 days.

Decision words: allow, deny (PreToolUse); ok, block (other events); timeout (exit 124);
error (any other non-zero exit); error-silent (exit 0 but stderr shows a crash such as a
traceback or "command not found"). An observer that swallowed an exception is error-silent,
never "ok": a hook that fails open must still leave a trace.

Redaction: values under secret-named keys become [REDACTED]; token-shaped strings are masked;
message-body fields keep only their length plus an 80-character head.

Limits (say them out loud): this log is NOT tamper-evident. It is a plain file the same user
can edit or delete. It shows what ran, not proof that nobody changed the record.

Kill switch: HARNESS_AUDIT_DISABLE=1. Logging never raises into the hook path.

CLI (read-only):  python3 hooks/lib/audit.py tail [-n 20] [--decision error-silent]

Stdlib only, Python 3.9+. Called by: hooks/lib/event.py (run_gate, run_observer),
tests/test_audit_relay.py.

---
type: code
kind: library
purpose: Append-only per-run hook audit log with redaction, decision words and 7-day retention
status: active
date: 2026-12-07
pii: none
tags: [scope/hooks, scope/observability]
---
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

RETENTION_DAYS = 7
CAP_STDERR = 1000
CAP_VALUE = 200
BODY_HEAD = 80

_SECRET_KEY = re.compile(r"token|secret|passw|api[_-]?key|authorization|cookie|credential", re.I)
_BODY_KEY = re.compile(r"^(body|text|content|message|blocks|initialComment|comment|html|prompt)$", re.I)
_SECRET_VAL = re.compile(r"(AKIA[0-9A-Z]{16}|xox[abposr]-[\w-]{8,}|Bearer\s+[\w.\-]{8,}|"
                         r"ghp_\w{20,}|glpat-[\w-]{12,}|eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{5,})")
_SILENT_ERR = re.compile(r"Traceback \(most recent|command not found|No such file or directory|"
                         r"Permission denied|SyntaxError|ModuleNotFoundError|ImportError|"
                         r"TypeError:|: line \d+: ")


def enabled() -> bool:
    return os.environ.get("HARNESS_AUDIT_DISABLE") != "1"


def redact_text(s: str, cap: int) -> str:
    """Mask token-shaped values, then cap the length."""
    s = _SECRET_VAL.sub("[REDACTED]", s or "")
    return s if len(s) <= cap else s[:cap] + f"...[+{len(s) - cap} chars]"


def summarize(value: Any, key: str = "", depth: int = 0) -> Any:
    """A redacted, size-bounded copy of a tool input."""
    if _SECRET_KEY.search(key):
        return "[REDACTED]"
    if isinstance(value, dict):
        if depth > 3:
            return f"{{...{len(value)} keys}}"
        return {str(k): summarize(v, str(k), depth + 1) for k, v in list(value.items())[:40]}
    if isinstance(value, list):
        out = [summarize(v, key, depth + 1) for v in value[:10]]
        return out + ([f"...[+{len(value) - 10} items]"] if len(value) > 10 else [])
    if isinstance(value, str):
        if _BODY_KEY.match(key):
            return {"len": len(value), "head": redact_text(value[:BODY_HEAD], BODY_HEAD + 40)}
        return redact_text(value, CAP_VALUE)
    return value


def decision_for(event_name: str, code: int, stderr: str = "") -> str:
    """Map an exit code (and stderr) to a decision word."""
    pre = (event_name or "").lower() == "pretooluse"
    if code == 0:
        if stderr and _SILENT_ERR.search(stderr):
            return "error-silent"
        return "allow" if pre else "ok"
    if code == 2:
        return "deny" if pre else "block"
    if code == 124:
        return "timeout"
    return "error"


def audit_dir(log_dir: Optional[Path] = None) -> Path:
    if log_dir is None:
        env = os.environ.get("HARNESS_LOG_DIR")
        home = os.environ.get("HARNESS_HOME")
        log_dir = Path(env) if env else (Path(home) if home else Path(__file__).resolve().parents[2]) / "logs"
    return Path(log_dir) / "hooks"


def prune(directory: Path, now: Optional[_dt.datetime] = None) -> int:
    """Delete audit files whose date is older than the retention window. Returns the count."""
    now = now or _dt.datetime.now(_dt.timezone.utc)
    cutoff = (now - _dt.timedelta(days=RETENTION_DAYS)).strftime("%Y-%m-%d")
    n = 0
    for p in directory.glob("audit-*.jsonl"):
        day = p.name[len("audit-"):-len(".jsonl")]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and day < cutoff:
            try:
                p.unlink()
                n += 1
            except OSError:
                pass
    return n


def _append(directory: Path, now: _dt.datetime, rec: Dict[str, Any]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"audit-{now.strftime('%Y-%m-%d')}.jsonl"
    data = (json.dumps(rec, default=str) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, data)  # one write on an O_APPEND fd: parallel hooks do not interleave lines
    finally:
        os.close(fd)
    marker = directory / ".last-prune"
    today = now.strftime("%Y-%m-%d")
    try:
        if not marker.exists() or marker.read_text().strip() != today:
            prune(directory, now)
            marker.write_text(today)
    except OSError:
        pass


def record(hook: str, kind: str, event_name: str, tool: str, tool_input: Any, code: int,
           duration_ms: int, stderr: str = "", note: str = "",
           log_dir: Optional[Path] = None, decision: str = "") -> None:
    """Append one audit line. Never raises. ``decision`` overrides the mapped word (used for
    an observer that swallowed an exception: exit 0 but error-silent)."""
    try:
        if not enabled():
            return
        now = _dt.datetime.now(_dt.timezone.utc)
        rec: Dict[str, Any] = {
            "ts": now.isoformat(timespec="milliseconds"), "hook": hook, "kind": kind,
            "event": event_name or "", "tool": redact_text(tool or "", CAP_VALUE),
            "input": summarize(tool_input) if tool_input else {}, "exit": code,
            "decision": decision or decision_for(event_name, code, stderr), "duration_ms": duration_ms,
            "stderr": redact_text(stderr or "", CAP_STDERR),
        }
        if note:
            rec["note"] = redact_text(note, CAP_VALUE)
        _append(audit_dir(log_dir), now, rec)
    except Exception:  # noqa: BLE001 - logging must never break a hook
        pass


def tail(n: int = 20, decision: str = "", log_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    """The most recent records (newest first), optionally only one decision word."""
    out: List[Dict[str, Any]] = []
    for f in sorted(audit_dir(log_dir).glob("audit-*.jsonl"), reverse=True):
        for line in reversed(f.read_text(encoding="utf-8", errors="replace").splitlines()):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not decision or r.get("decision") == decision:
                out.append(r)
                if len(out) >= n:
                    return out
    return out


def main(argv: List[str]) -> int:
    if not argv or argv[0] != "tail":
        sys.stderr.write("usage: audit.py tail [-n N] [--decision WORD]\n")
        return 2
    n = int(argv[argv.index("-n") + 1]) if "-n" in argv else 20
    want = argv[argv.index("--decision") + 1] if "--decision" in argv else ""
    for r in reversed(tail(n, want)):
        print(f"{r['ts']} {r['event']:16} {r['decision']:12} {r['duration_ms']:>5}ms "
              f"{r['hook']:22} {r.get('tool', '')[:40]}"
              + (f"  STDERR: {r['stderr'][:120]}" if r["decision"] not in ("allow", "ok") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

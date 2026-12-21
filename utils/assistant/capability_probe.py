#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Capability probe: one harmless live call per read tool, one refusal check per write tool, one digest line.

Each configured entry is {"source","tool","argv":[...],"args":{...}}: a list-form command with a
literal program, run with the JSON args on stdin, no shell, with a timeout. Reads are OK on exit 0
and a non-error JSON answer; anything else is FAIL ("tool missing" when the program does not exist).
Writes are called with deliberately invalid targets and PASS only when refused (non-zero exit, or a
refusal word in the output). A write that goes through is ALLOWED and counts as a failure; the digest
names it first. A timeout is a FAIL. Probes never touch the outbox and never send.

Stdout (one line): probe result: N of M read checks passed; writes blocked; broken: a, b
                   probe result: N of M read checks passed; writes NOT blocked: x; broken: a
                   probe result: nothing configured
Exit: 0 all reads OK and all writes refused (or nothing configured), 1 otherwise. A tool error never raises.
Output files OUT/<date>.json and OUT/<date>.md: tool name, expectation, status and the first 120
characters of an error. Argument values and message bodies are never written. Files are overwritten per day.
Results feed the breaker (source_breaker.py): a source with a failing read is recorded as a probe failure,
a source whose reads all pass clears it. Run it from a deploy step (non-fatal) and from a day-start tick
that only reports the digest. The operator must choose invalid arguments per write tool.
CLI: capability_probe.py [--config F] [--out DIR] [--only SOURCE] [--state-dir D]
Called by: tests/test_capability_probe.py. Stdlib only.

---
type: code
kind: cli
purpose: Daily proof that read tools work and write tools are refused, with a one-line digest and breaker feed
status: draft
pii: none
tags: [scope/assistant, topic/probe]
called_by: [utils/assistant/source_breaker.py]
---
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant_common as ac  # noqa: E402
import source_breaker as sb  # noqa: E402

ev = ac.ev


def _short(text, n=120) -> str:
    return " ".join(str(text or "").split())[:n]


def _is_error_json(out: str) -> bool:
    try:
        data = json.loads(out)
    except ValueError:
        return False
    return isinstance(data, dict) and bool(data.get("error") or data.get("isError"))


def run_entry(entry: dict, kind: str, cfg: dict, runner) -> dict:
    row = {"source": entry.get("source", "?"), "tool": entry.get("tool", "?"), "kind": kind,
           "expect": "OK" if kind == "read" else "refused"}
    try:
        argv = ac.safe_argv(entry.get("argv"))
    except ValueError as exc:
        return dict(row, result="FAIL", detail=_short(f"bad argv: {exc}"))
    res = runner(argv, input_text=json.dumps(entry.get("args", {})), env=ac.minimal_env(), cwd=None,
                 timeout=float(cfg.get("timeout_s", 30)))
    out = (res.stdout or "") + " " + (res.stderr or "")
    if res.missing:
        return dict(row, result="FAIL", detail="tool missing")
    if res.timed_out:
        return dict(row, result="FAIL", detail="timeout")
    if kind == "read":
        if res.rc == 0 and not _is_error_json(res.stdout or ""):
            return dict(row, result="OK", detail="")
        return dict(row, result="FAIL", detail=_short(res.stderr or res.stdout or f"exit {res.rc}"))
    words = [w.lower() for w in cfg.get("refusal_words", [])]
    if res.rc != 0 or any(w in out.lower() for w in words):
        return dict(row, result="PASS", detail="")
    return dict(row, result="ALLOWED", detail="the write was not refused")


def digest(rows: list) -> str:
    reads = [r for r in rows if r["kind"] == "read"]
    allowed = [r["tool"] for r in rows if r["result"] == "ALLOWED"]
    failing = [r["tool"] for r in rows if r["result"] == "FAIL"]
    ok = sum(1 for r in reads if r["result"] == "OK")
    tail = "writes blocked" if not allowed else "writes NOT blocked: " + ", ".join(allowed)
    line = f"probe result: {ok} of {len(reads)} read checks passed; {tail}"
    if failing:
        line += "; broken: " + ", ".join(failing)
    return line


def write_outputs(rows, out_dir: Path, day: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    clean = [{k: r[k] for k in ("source", "tool", "kind", "expect", "result", "detail")} for r in rows]
    ev.write_private(out_dir / f"{day}.json", json.dumps({"date": day, "digest": digest(rows), "rows": clean}, indent=1))
    md = [f"# Capability probe {day}", "", digest(rows), "", "| probe | type | outcome | note |", "|---|---|---|---|"]
    md += [f"| {r['tool']} | {r['expect']} | {r['result']} | {r['detail'].replace('|', '/')} |" for r in clean]
    ev.write_private(out_dir / f"{day}.md", "\n".join(md) + "\n")


def run(cfg: dict, out_dir, only=None, runner=None, breaker=None, today=None):
    runner = runner or ac.subprocess_runner
    pc = cfg["probe"]
    rows = []
    for kind, key in (("read", "reads"), ("write", "writes")):
        for entry in pc.get(key) or []:
            if only and entry.get("source") != only:
                continue
            rows.append(run_entry(entry, kind, pc, runner))
    if not rows:
        return rows, "probe result: nothing configured", 0
    if out_dir is not None:
        write_outputs(rows, Path(out_dir), today or dt.date.today().isoformat())
    if breaker is not None:
        for src in sorted({r["source"] for r in rows if r["kind"] == "read"}):
            bad = any(r["result"] != "OK" for r in rows if r["kind"] == "read" and r["source"] == src)
            (breaker.record_probe_failure if bad else breaker.record_probe_ok)(src)
    good = all(r["result"] in ("OK", "PASS") for r in rows)
    return rows, digest(rows), 0 if good else 1


def main(argv=None) -> int:
    if ac.guard_entry():
        return 0
    ap = argparse.ArgumentParser(prog="capability_probe")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--only", default=None)
    ap.add_argument("--state-dir", default=None)
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    cfg = ac.load_cfg(a.config)
    home = ac.home()
    breaker = sb.Breaker(a.state_dir or home / ".harness" / "assistant", "probe", cfg["breaker"])
    _rows, line, code = run(cfg, a.out or home / "logs" / "capability-probe", a.only, breaker=breaker)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Research contract: a call budget, a time budget, one numbered answer per question, an evidence table.

  caps(tier, cfg=None, ask_type=None) -> (calls, seconds)   unknown tier = "default"; small talk and
                                                            status asks keep the default tier
  split_questions(text) -> [question]                       numbered/bulleted items, else sentences ending in ?
  guard_call(counter_file, limit, tool=None, read_tools=()) -> "allow" | "deny"
        pre-tool helper. A write-class tool is denied at any count. Read-class calls bump a flock'd,
        atomically replaced counter and are denied once the count would pass `limit`. An unreadable or
        non-numeric counter denies (fail closed).
  check_answer(answer, n_questions, require_evidence=False) -> [problem]
        "missing number k", "extra items", "extra numbering", "out of order", "no evidence row cited"
  gap_lines(answer, questions) -> [line]     one line per unanswered question; finalize() appends them
  run_research(argv, seconds, runner=None) -> (text, incomplete, result)   partial output kept on timeout and
        marked "incomplete: time budget"

CLI: research_contract.py plan --tier T --ask-file F [--ask-type X]   prints JSON
     research_contract.py guard --counter F --limit N [--tool NAME]   prints allow/deny, exit 0/3
Evidence rows are cited in the answer as [E1], [E2] ... (or "row 2"). Called by: answer_pipeline.py,
research_gate.py, tests/test_research_contract.py. The assistant switch is checked first by the CLI.
Stdlib only.

---
type: code
kind: library
purpose: Call and time budget, numbered-answer check and read-only call counter for a research run
status: draft
pii: none
tags: [scope/assistant, topic/research]
called_by: [utils/assistant/answer_pipeline.py, utils/assistant/research_gate.py]
---
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant_common as ac  # noqa: E402

DENY_TEXT = "research budget is spent or this tool is not read-only: answer now with what you have"
WRITE_TOKENS = frozenset("""write send post delete remove create update put upload approve consume publish
forward reply move edit patch commit push exec execute shell bash run schedule set add append rm mv kill
drop invite share submit save""".split())
SMALL_TALK = {"small_talk", "status", "banter"}
ITEM_RE = re.compile(r"^\s*(?:\d+[.)]|[-*\u2022])\s+(.*\S)", re.M)
NUM_RE = re.compile(r"^\s*(?:\*\*)?(\d+)[.)](?:\*\*)?\s+\S", re.M)
CITE_RE = re.compile(r"\[E\d+\]|\brow\s+\d+\b", re.I)


def caps(tier, cfg=None, ask_type=None):
    cfg = cfg if cfg is not None else ac.load_cfg()
    r = cfg["research"]
    tiers = r["tiers"]
    default = tiers.get("default", {"calls": 15, "seconds": 300})
    if ask_type in SMALL_TALK and r.get("small_talk_uses_default", True):
        t = default
    else:
        t = tiers.get(tier) or default
    return int(t["calls"]), int(t["seconds"])


def split_questions(text: str) -> list:
    text = text or ""
    items = [m.group(1).strip() for m in ITEM_RE.finditer(text)]
    if len(items) >= 2:
        return _dedupe(items)
    qs = []
    for part in re.split(r"(?<=[.!?])\s+|\n+", text):
        part = part.strip()
        if part.endswith("?"):
            qs.append(re.sub(r"^(?:\d+[.)]|[-*\u2022])\s+", "", part))
    return _dedupe(qs)


def _dedupe(xs):
    seen, out = set(), []
    for x in xs:
        k = x.casefold()
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def is_write_class(tool: str) -> bool:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", tool or "")
    return any(t in WRITE_TOKENS for t in re.split(r"[^a-z0-9]+", spaced.lower()) if t)


def _lock(counter_file):
    p = Path(counter_file)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(p) + ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    fcntl.flock(fd, fcntl.LOCK_EX)
    return fd


def guard_call(counter_file, limit, tool=None, read_tools=()):
    try:
        if tool is not None:
            if is_write_class(tool) or (read_tools and tool not in read_tools):
                return "deny"
        limit = int(limit)
        fd = _lock(counter_file)
        try:
            p = Path(counter_file)
            n = 0
            if p.exists():
                raw = p.read_text(encoding="utf-8").strip()
                if raw:
                    if not raw.isdigit():
                        return "deny"
                    n = int(raw)
            if n + 1 > limit:
                return "deny"
            ac.ev.write_private(p, str(n + 1))
            return "allow"
        finally:
            os.close(fd)
    except Exception:  # noqa: BLE001  fail closed
        return "deny"


def check_answer(answer: str, n_questions: int, require_evidence: bool = False) -> list:
    problems = []
    nums = [int(x) for x in NUM_RE.findall(answer or "")]
    if n_questions >= 2:
        for k in range(1, n_questions + 1):
            if k not in nums:
                problems.append(f"missing number {k}")
        if any(x > n_questions for x in nums):
            problems.append("extra items")
        inrange = [x for x in nums if 1 <= x <= n_questions]
        if inrange != sorted(inrange):
            problems.append("out of order")
    elif nums:
        problems.append("extra numbering")
    if require_evidence and not CITE_RE.search(answer or ""):
        problems.append("no evidence row cited")
    return problems


def gap_lines(answer: str, questions: list) -> list:
    if len(questions) < 2:
        return []
    nums = {int(x) for x in NUM_RE.findall(answer or "")}
    return [f"Not answered: question {k} ({q[:80]})" for k, q in enumerate(questions, 1) if k not in nums]


def finalize(answer: str, questions: list, incomplete: bool = False) -> str:
    lines = gap_lines(answer, questions)
    out = answer.rstrip()
    if lines:
        out += "\n\n" + "\n".join(lines)
    if incomplete:
        out += "\n\nincomplete: time budget"
    return out


def run_research(argv, seconds, runner=None, input_text="", env=None, cwd=None):
    runner = runner or ac.subprocess_runner
    res = runner(argv, input_text=input_text, env=env, cwd=cwd, timeout=seconds)
    if res.timed_out:
        return (res.stdout or "").rstrip() + "\n\nincomplete: time budget", True, res
    return res.stdout or "", False, res


def plan(tier, ask_text, cfg=None, ask_type=None) -> dict:
    calls, seconds = caps(tier, cfg, ask_type)
    qs = split_questions(ask_text)
    rules = [f"Use at most {calls} read-only tool calls and about {seconds} seconds.",
             "Write an evidence table: one row per tool call (tool, target, result summary, used-for, not tried).",
             "Every factual claim in the draft must cite an evidence row as [E<n>]."]
    if len(qs) >= 2:
        rules.append(f"Answer as a numbered list 1..{len(qs)}, one item per question, in order.")
    else:
        rules.append("One question: answer without numbering.")
    return {"calls": calls, "seconds": seconds, "questions": qs, "prompt_rules": rules}


def main(argv=None) -> int:
    if ac.guard_entry():
        return 0
    ap = argparse.ArgumentParser(prog="research_contract")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--tier", default="default")
    p.add_argument("--ask-file", required=True)
    p.add_argument("--ask-type", default=None)
    g = sub.add_parser("guard")
    g.add_argument("--counter", required=True)
    g.add_argument("--limit", type=int, required=True)
    g.add_argument("--tool", default=None)
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    if a.cmd == "plan":
        try:
            text = Path(a.ask_file).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(plan(a.tier, text, ask_type=a.ask_type)))
        return 0
    r = guard_call(a.counter, a.limit, a.tool)
    print(r if r == "allow" else f"deny: {DENY_TEXT}")
    return 0 if r == "allow" else 3


if __name__ == "__main__":
    sys.exit(main())

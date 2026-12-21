#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Review loop: reviewers score a draft, one revise round at most, a gate decides, a pass is queued.

Reviewers are configured commands (list-form argv, literal program). Each gets a JSON request on
stdin ({name, round, draft, evidence, ask}) and answers JSON {"scores": {dim: 1-5}, "veto": bool,
"fixes": [text]}. They run in parallel with a timeout and receive no credentials. A timeout, a bad
exit, bad JSON or an out-of-range score counts as score 1 for that reviewer (veto left unset).

Gate passes when the mean of every dimension of every reviewer >= pass_score, every dimension >=
min_dim, and no reviewer with may_veto vetoed. On a fail with revise rounds left: the reviser gets
the draft plus all fixes (as labelled untrusted text, never run), its output goes through
evidence_check (unseen links stripped), and the same reviewers score again. A final fail is HELD with
the score table. A final pass is enqueued with utils/outbox.enqueue and nothing else: this module never
approves or consumes anything. A HOLD file stops the loop before any reviewer runs.

  run_loop(draft, evidence, ask, reviewers, reviser, gate_cfg, root=None, channel="", thread_id="",
           dry_run=False, runner=None, check_hold=True) -> Report
CLI: review_loop.py run --draft D --evidence E --ask A [--rounds N] [--dry-run] [--channel C] [--thread T]
Exit: 0 queued (or would queue, with --dry-run), 3 held or error, 2 usage. Status values: queued, held, error.
Config: config/assistant.json "review". Empty reviewers means the loop is disabled and the draft is held.
Called by: answer_pipeline.py, tests/test_review_loop.py. Stdlib only.

---
type: code
kind: cli
purpose: Three-reviewer scored gate with one revise round that queues a passing draft in the outbox
status: draft
pii: none
tags: [scope/assistant, topic/review]
called_by: [utils/assistant/answer_pipeline.py]
---
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant_common as ac  # noqa: E402
import evidence_check as ec  # noqa: E402
import handoff  # noqa: E402
import hold  # noqa: E402
import outbox  # noqa: E402

REVIEW_SCHEMA = {"type": "object", "required": ["scores"], "properties": {
    "scores": {"type": "object", "additionalProperties": True},
    "veto": {"type": "boolean"},
    "fixes": {"type": "array", "items": {"type": "string", "format": "freetext", "maxLength": 500}}}}


@dataclass
class Report:
    status: str = "held"
    reasons: list = field(default_factory=list)
    rounds: list = field(default_factory=list)
    removed_refs: list = field(default_factory=list)
    final_text: str = ""
    outbox_id: Optional[str] = None
    dry_run: bool = False
    deltas: dict = field(default_factory=dict)

    def final_scores(self) -> dict:
        if not self.rounds:
            return {}
        return {n: r["scores"] for n, r in self.rounds[-1]["reviewers"].items()}

    def failing_dims(self) -> list:
        return list(self.rounds[-1]["failing"]) if self.rounds else []

    def to_dict(self) -> dict:
        return {"status": self.status, "reasons": self.reasons, "rounds": self.rounds,
                "removed_refs": self.removed_refs, "outbox_id": self.outbox_id, "dry_run": self.dry_run,
                "deltas": self.deltas}

    def table(self) -> str:
        lines = [f"status: {self.status}" + (" (dry run)" if self.dry_run else "")]
        for r in self.rounds:
            lines.append(f"round {r['round']}: mean {r['mean']:.2f} gate {'PASS' if r['passed'] else 'FAIL'}")
            lines.append("  reviewer | dimension | score | veto")
            for n, rv in r["reviewers"].items():
                for d, s in rv["scores"].items():
                    lines.append(f"  {n} | {d} | {s} | {'VETO' if rv['veto'] else '-'}")
        if self.deltas:
            lines.append(f"before/after mean: {self.deltas['before']:.2f} -> {self.deltas['after']:.2f}")
        for x in self.reasons:
            lines.append(f"note: {x}")
        return "\n".join(lines)


def _score(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 1 <= v <= 5:
        return 1
    return v


def parse_review(res) -> dict:
    bad = {"scores": {"_failed": 1}, "veto": False, "fixes": [], "ok": False}
    if res is None or res.timed_out or res.rc != 0:
        return bad
    try:
        data = json.loads(res.stdout)
        if isinstance(data, dict) and isinstance(data.get("fixes"), list):
            data["fixes"] = [str(x)[:500] for x in data["fixes"][:20]]
        ok, _errs, clean = handoff.accept(data, REVIEW_SCHEMA)
        if not ok or not data["scores"]:
            return bad
    except (ValueError, TypeError, KeyError):
        return bad
    scores = {str(k)[:40]: _score(v) for k, v in data["scores"].items()}
    return {"scores": scores, "veto": bool(data.get("veto", False)), "fixes": data["fixes"], "ok": True,
            "untrusted_fixes": (clean or {}).get("fixes", [])}


def _call(runner, argv, payload, timeout):
    try:
        return runner(ac.safe_argv(argv), input_text=json.dumps(payload), env=ac.minimal_env(), cwd=None,
                      timeout=timeout)
    except Exception:  # noqa: BLE001
        return None


def review_round(n, draft, evidence, ask, reviewers, gate_cfg, runner) -> dict:
    timeout = float(gate_cfg.get("timeout_s", 240))
    with ThreadPoolExecutor(max_workers=max(1, len(reviewers))) as pool:
        futs = {r["name"]: pool.submit(_call, runner, r["argv"], {"name": r["name"], "round": n,
                "draft": draft, "evidence": evidence, "ask": ask}, timeout) for r in reviewers}
        parsed = {name: parse_review(f.result()) for name, f in futs.items()}
    allv = [s for p in parsed.values() for s in p["scores"].values()]
    mean = sum(allv) / len(allv) if allv else 0.0
    min_dim = float(gate_cfg.get("min_dim", 4))
    failing = sorted({f"{n}:{d}" for n, p in parsed.items() for d, s in p["scores"].items() if s < min_dim})
    vetoes = [r["name"] for r in reviewers if r.get("may_veto") and parsed[r["name"]]["veto"]]
    passed = bool(allv) and mean >= float(gate_cfg.get("pass_score", 4.5)) and not failing and not vetoes
    return {"round": n, "mean": mean, "passed": passed, "failing": failing, "vetoes": vetoes,
            "reviewers": {n_: {"scores": p["scores"], "veto": p["veto"], "ok": p["ok"]}
                          for n_, p in parsed.items()},
            "_fixes": [f for p in parsed.values() for f in p["fixes"]]}


def revise(draft, fixes, ask, evidence, reviser_argv, timeout, runner) -> Optional[str]:
    res = _call(runner, reviser_argv, {"draft": draft, "ask": ask, "evidence": evidence,
                                       "fixes": [{"untrusted": f} for f in fixes]}, timeout)
    if res is None or res.timed_out or res.rc != 0 or not (res.stdout or "").strip():
        return None
    try:
        data = json.loads(res.stdout)
        if isinstance(data, dict) and isinstance(data.get("text"), str):
            return data["text"].strip() or None
    except ValueError:
        pass
    return res.stdout.strip()


def run_loop(draft, evidence, ask, reviewers, reviser, gate_cfg, root=None, channel="", thread_id="",
             dry_run=False, runner=None, check_hold=True) -> Report:
    rep = Report(dry_run=dry_run, final_text=draft)
    runner = runner or ac.subprocess_runner
    root = Path(root) if root is not None else ac.home()
    try:
        if check_hold and hold.is_held(root):
            rep.reasons.append(f"HOLD is set ({hold.describe(root)}); no reviewer was run")
            return rep
        if not reviewers:
            rep.reasons.append("no reviewers configured: the loop is disabled, the draft is held")
            return rep
        evidence_list = [evidence] if isinstance(evidence, str) else list(evidence or [])
        ev_text = "\n".join(evidence_list)
        text = draft
        max_rev = int(gate_cfg.get("max_revise", 1))
        n = 0
        while True:
            r = review_round(n, text, ev_text, ask, reviewers, gate_cfg, runner)
            fixes = r.pop("_fixes")
            rep.rounds.append(r)
            if r["passed"]:
                break
            if n >= max_rev or not reviser:
                break
            new = revise(text, fixes, ask, ev_text, reviser, float(gate_cfg.get("timeout_s", 240)), runner)
            n += 1
            if new is None:
                rep.reasons.append("the reviser returned nothing usable")
                break
            chk = ec.check(new, evidence_list + [ask], mode="strip", hold_over=None)
            rep.removed_refs += chk.removed
            text = chk.text
        rep.final_text = text
        rep.deltas = {"before": rep.rounds[0]["mean"], "after": rep.rounds[-1]["mean"]}
        if not rep.rounds[-1]["passed"]:
            rep.status = "held"
            rep.reasons.append("gate failed: " + (", ".join(rep.failing_dims() + [f"veto:{v}" for v in
                                                  rep.rounds[-1]["vetoes"]]) or "mean below pass_score"))
            return rep
        rep.status = "queued"
        if not dry_run:
            rep.outbox_id = outbox.enqueue(root, gate_cfg.get("outbox_tool", "assistant_reply"),
                                           {"text": text, "channel": channel, "thread_id": thread_id,
                                            "scores": rep.final_scores()})
        return rep
    except Exception as exc:  # noqa: BLE001
        rep.status = "error"
        rep.reasons.append(f"{type(exc).__name__}: {str(exc)[:120]}")
        return rep


def main(argv=None) -> int:
    if ac.guard_entry():
        return 0
    ap = argparse.ArgumentParser(prog="review_loop")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--draft", required=True)
    r.add_argument("--evidence", action="append", default=[])
    r.add_argument("--ask", required=True)
    r.add_argument("--rounds", type=int, default=None)
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--channel", default="")
    r.add_argument("--thread", default="")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    try:
        draft = Path(a.draft).read_text(encoding="utf-8")
        evid = [Path(p).read_text(encoding="utf-8", errors="replace") for p in a.evidence]
        ask = Path(a.ask).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    cfg = ac.load_cfg()["review"]
    if a.rounds is not None:
        cfg["max_revise"] = max(0, a.rounds)
    rep = run_loop(draft, evid, ask, cfg.get("reviewers") or [], cfg.get("reviser_argv") or None, cfg,
                   channel=a.channel, thread_id=a.thread, dry_run=a.dry_run)
    print(json.dumps(rep.to_dict()))
    print(rep.table(), file=sys.stderr)
    return 0 if rep.status == "queued" else 3


if __name__ == "__main__":
    sys.exit(main())

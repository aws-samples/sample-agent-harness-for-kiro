#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Polish Loop convergence controller: the Crucible engine.

A pure controller. The reviewer and fixer LLM calls are injected as callables, so the loop is
fully testable with fakes and carries no model or connector dependency.

    select council -> for round in 1..max_iter:
      review (each reviewer) -> normalize (polish_score) -> dual gate
        converged when min >= T - HYSTERESIS AND weighted avg >= T AND no aletheia veto
      guards: plateau (avg moved < 0.2 for 2 rounds -> stop), ping-pong (a finding that keeps
              coming back is CONTESTED and escalated, not re-fixed), regression (a dimension
              dropping > 0.5 vs best -> re-fix from best with that dimension protected),
              voice drift (prose: reject a fix that erodes the author's voice),
              scoring drift (identical artifact -> keep the prior score), budget (wall clock /
              cost), accept-current (a human says "good enough" at a round boundary)
      prioritize findings -> fixer -> next round
    no convergence -> return the BEST artifact, the history and an escalation reason

    review_fn(artifact: str, reviewer: str) -> dict           raw reviewer output
    fix_fn(artifact: str, findings: list, protect_dims: set) -> str
    LoopConfig.on_round(run_id, round_result) -> None         optional log / learning sink

Stdlib only. Called by: workflows/polish-loop.md, .kiro/skills/polish-loop/SKILL.md (via zeus),
tests/test_quality_utils.py

---
type: code
kind: cli
purpose: Polish Loop convergence controller (the Crucible engine)
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations

import hashlib
import logging
import os
import sys
import time
import uuid
from dataclasses import dataclass, field

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.polish_score import ScoreRecord, aletheia_veto, normalize_review, prioritize_findings  # noqa: E402

log = logging.getLogger(__name__)

HYSTERESIS = 0.25
REGRESSION_DROP = 0.5
PLATEAU_DELTA = 0.2
PLATEAU_ROUNDS = 2
VOICE_DRIFT_LIMIT = 0.6
DEFAULT_MAX_ITER = 4


@dataclass
class LoopConfig:
    threshold: float = 4.0
    max_iter: int = DEFAULT_MAX_ITER
    content_type: str = "comms"
    template: str = "STANDARD"
    perishable: bool = False          # aletheia UNVERIFIED also vetoes
    voice_guard: bool = True          # prose only
    max_wall_clock_s: float = 0.0     # 0 = no cap
    max_usd: float = 0.0              # 0 = no cap
    cost_per_call_usd: float = 0.0
    accept_current_fn: object = None  # callable() -> bool, checked at each round boundary
    on_round: object = None           # callable(run_id, RoundResult) -> None; errors ignored
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])


@dataclass
class RoundResult:
    round_no: int
    records: list
    overall_min: float
    overall_avg: float
    converged: bool
    artifact_hash: str
    note: str = ""


@dataclass
class LoopResult:
    run_id: str
    converged: bool
    rounds: int
    best_artifact: str
    best_avg: float
    history: list
    escalation: str = ""
    contested: list = field(default_factory=list)


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def weighted_avg(records: list[ScoreRecord]) -> float:
    """Reviewer-weighted mean of member scores."""
    den = sum(r.weight for r in records)
    return sum(r.member_score * r.weight for r in records) / den if den else 0.0


def voice_fingerprint(text: str) -> dict:
    """Cheap voice signature: sentence-length variance + first-person density."""
    sents = [s for s in text.replace("!", ".").replace("?", ".").split(".") if s.strip()]
    lengths = [len(s.split()) for s in sents] or [0]
    mean = sum(lengths) / len(lengths)
    words = text.lower().split()
    return {"len_var": sum((x - mean) ** 2 for x in lengths) / len(lengths),
            "fp_density": sum(w in ("i", "i'm", "i've", "i'll", "my", "we", "our") for w in words)
            / (len(words) or 1)}


def voice_distance(a: dict, b: dict) -> float:
    """0 = identical voice."""
    return (abs(a["len_var"] - b["len_var"]) / max(a["len_var"], b["len_var"], 1)
            + abs(a["fp_density"] - b["fp_density"]))


def _dim_map(records: list[ScoreRecord]) -> dict[str, float]:
    return {f"{r.reviewer}:{d['name']}": d["score"] for r in records for d in r.dimensions}


def run_polish_loop(content: str, reviewers: list[str], review_fn, fix_fn,
                    cfg: LoopConfig | None = None) -> LoopResult:
    """Iterate review + fix until converged or a guard stops it. See the module docstring."""
    cfg = cfg or LoopConfig()
    T = cfg.threshold
    start, calls = time.time(), 0
    artifact = content
    orig_voice = voice_fingerprint(content) if cfg.voice_guard else None
    best_artifact, best_avg, best_dims = artifact, -1.0, {}
    history: list[RoundResult] = []
    seen: dict[str, int] = {}
    contested: list[str] = []
    plateau, prev_avg = 0, None
    cache: dict[str, tuple[str, ScoreRecord]] = {}

    def done(converged: bool, rounds: int, art: str, avg: float, why: str = "") -> LoopResult:
        return LoopResult(cfg.run_id, converged, rounds, art, avg, history, why, contested)

    for rnd in range(1, cfg.max_iter + 1):
        if cfg.accept_current_fn is not None:
            try:
                if cfg.accept_current_fn():
                    return done(False, rnd - 1, best_artifact, best_avg,
                                "accepted-current by user at round boundary")
            except Exception:  # noqa: BLE001
                pass
        if cfg.max_wall_clock_s and time.time() - start > cfg.max_wall_clock_s:
            return done(False, rnd - 1, best_artifact, best_avg,
                        f"budget abort: wall-clock {cfg.max_wall_clock_s}s exceeded")
        if cfg.max_usd and cfg.cost_per_call_usd and calls * cfg.cost_per_call_usd > cfg.max_usd:
            return done(False, rnd - 1, best_artifact, best_avg,
                        f"budget abort: cost ${cfg.max_usd} exceeded (~{calls} calls)")

        h = _hash(artifact)
        records = []
        for rv in reviewers:
            if rv in cache and cache[rv][0] == h:     # scoring-drift guard
                records.append(cache[rv][1])
                continue
            rec = normalize_review(review_fn(artifact, rv), perishable_unverified=cfg.perishable)
            calls += 1
            cache[rv] = (h, rec)
            records.append(rec)

        mn, avg = min(r.member_score for r in records), weighted_avg(records)
        veto_ok, veto_why = aletheia_veto(records)
        converged = mn >= T - HYSTERESIS and avg >= T and veto_ok
        rr = RoundResult(rnd, records, mn, avg, converged, h, "" if veto_ok else veto_why)
        history.append(rr)
        if cfg.on_round is not None:
            try:
                cfg.on_round(cfg.run_id, rr)
            except Exception as e:  # noqa: BLE001 - logging must never break the loop
                log.warning("on_round failed: %s", e)
        if veto_ok and avg > best_avg:
            best_artifact, best_avg, best_dims = artifact, avg, _dim_map(records)
        if converged:
            return done(True, rnd, artifact, avg)

        plateau = plateau + 1 if prev_avg is not None and abs(avg - prev_avg) < PLATEAU_DELTA else 0
        prev_avg = avg
        if plateau >= PLATEAU_ROUNDS:
            return done(False, rnd, best_artifact, best_avg,
                        f"plateau: avg moved <{PLATEAU_DELTA} for {PLATEAU_ROUNDS} rounds; stuck below {T}")

        active = []
        for f in prioritize_findings(records):
            seen[f.fingerprint] = seen.get(f.fingerprint, 0) + 1
            if seen[f.fingerprint] >= 2:              # ping-pong guard
                if f.fingerprint not in contested:
                    contested.append(f.fingerprint)
                continue
            active.append(f)
        if not active:
            return done(False, rnd, best_artifact, best_avg,
                        "no non-contested findings remain but threshold unmet")

        protect: set[str] = set()
        new = fix_fn(artifact, active, protect)
        calls += 1
        if best_dims:                                 # regression guard
            cur = _dim_map([normalize_review(review_fn(new, rv), perishable_unverified=cfg.perishable)
                            for rv in reviewers])
            calls += len(reviewers)
            regressed = {k.split(":", 1)[1] for k, v in best_dims.items()
                         if k in cur and v - cur[k] > REGRESSION_DROP}
            if regressed:
                protect |= regressed
                new = fix_fn(best_artifact, active, protect)
                calls += 1
        if orig_voice is not None and voice_distance(orig_voice, voice_fingerprint(new)) > VOICE_DRIFT_LIMIT:
            new = best_artifact                       # reject a voice-eroding edit
        artifact = new

    return done(False, cfg.max_iter, best_artifact, best_avg,
                f"max_iter={cfg.max_iter} reached without convergence; returning best (avg={best_avg:.2f})")

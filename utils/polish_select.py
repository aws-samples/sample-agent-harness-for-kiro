#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Polish Loop (the Crucible) reviewer selection: fallback, validator and audit.

The orchestrator (zeus) is the live selector: it reads the ask and picks the reviewer council,
using the templates and invariants below as guidance. This module is not the decider. It gives:
  fallback(content_type, audience, risk, stage) -> deterministic default council
  validate(reviewers) -> (ok, violations)          invariants: aletheia present, cap, no dupes
  audit(chosen, ...) -> drift record vs the deterministic baseline (feeds the learning loop:
                        consistent overrides mean the template is wrong)

Every reviewer named here is an agent shipped in .kiro/agents/.
Stdlib only. Called by: .kiro/skills/polish-loop/SKILL.md, workflows/polish-loop.md,
tests/test_quality_utils.py

---
type: code
kind: lib
purpose: Reviewer selection for the Polish Loop: fallback, validator and audit
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/lib]
---
"""
from __future__ import annotations

CAP = 7
ALETHEIA = "aletheia"

TEMPLATES: dict[str, list[str]] = {
    "NIMBLE": ["aletheia", "aristarchus"],
    "STANDARD": ["aletheia", "aristarchus", "chiron", "themis"],
    "CUSTOMER-EXTERNAL": ["aletheia", "aristarchus", "chiron", "themis", "hermes", "pistis"],
    "NARRATIVE": ["aletheia", "orpheus", "aristarchus", "sappho", "chiron"],
    "DEEP": ["aletheia", "chiron", "themis", "socrates", "orpheus", "sappho"],
    "WEB-REPORT": ["aletheia", "athena", "apelles", "pistis", "sappho", "themis"],
    "CODE": ["aletheia", "prometheus", "socrates"],
}
THRESHOLDS = {"NIMBLE": 4.0, "STANDARD": 4.0, "CODE": 4.0, "CUSTOMER-EXTERNAL": 4.5,
              "NARRATIVE": 4.5, "DEEP": 4.5, "WEB-REPORT": 4.5}
FIXERS = {"comms": "calliope", "narrative": "calliope", "report": "clio", "code": "prometheus",
          "web": "athena", "deck": "athena", "design": "athena"}
# Dropped first when over CAP; aletheia is never dropped.
DROP_ORDER = ["echo", "pistis", "orpheus", "apelles", "clio", "daedalus", "socrates", "hermes",
              "themis", "sappho", "chiron", "aristarchus", "athena", "prometheus"]
PROSE = ("comms", "customer", "narrative", "blog", "report", "trip-report", "weekly")
VISUAL = ("web", "deck", "visual", "web-report")
NARRATIVE = ("narrative", "blog", "report", "trip-report", "weekly")


def enforce_cap(reviewers: list[str]) -> list[str]:
    """Dedup (order kept) and drop low-priority reviewers until len <= CAP."""
    s = list(dict.fromkeys(reviewers))
    for cand in DROP_ORDER:
        if len(s) <= CAP:
            break
        if cand in s and cand != ALETHEIA:
            s.remove(cand)
    return s


def base_template(content_type: str, stakes: int) -> str:
    """Template name for a content type and stakes level (1-3)."""
    ct = content_type.lower()
    if ct == "code":
        return "CODE"
    if ct in VISUAL:
        return "WEB-REPORT"
    if ct in NARRATIVE:
        return "NARRATIVE" if stakes < 3 else "DEEP"
    if stakes <= 1:
        return "NIMBLE"
    if ct == "customer" or stakes >= 3:
        return "CUSTOMER-EXTERNAL"
    return "STANDARD"


def fallback(content_type: str = "comms", audience: int = 2, risk: int = 2, stage: int = 2) -> dict:
    """Deterministic default council. Returns {template, reviewers, threshold, fixer, stakes}."""
    stakes = max(audience, risk, stage)
    ct = content_type.lower()
    template = base_template(ct, stakes)
    s = list(TEMPLATES[template])
    is_prose, is_visual, is_narr = ct in PROSE, ct in VISUAL, ct in NARRATIVE
    is_customer = ct == "customer" or (ct == "comms" and stakes >= 3)
    adds = [ALETHEIA]                                              # I1 always
    adds += ["athena"] if ct in ("web", "deck", "design", "code") else []   # structure
    adds += ["apelles"] if is_visual else []
    adds += ["socrates"] if stakes >= 3 else []
    adds += ["orpheus"] if is_narr else []
    adds += ["pistis"] if is_customer or is_visual else []
    adds += ["aristarchus"] if is_prose else []
    adds += ["sappho"] if is_prose and (is_customer or is_narr or is_visual) else []
    for a in adds:
        if a not in s:
            s.append(a)
    return {"template": template, "reviewers": enforce_cap(s), "threshold": THRESHOLDS.get(template, 4.0),
            "fixer": FIXERS.get(ct, "calliope"), "stakes": stakes}


def validate(reviewers: list[str]) -> tuple[bool, list[str]]:
    """Check the invariants on any council (chosen or fallback)."""
    v = []
    if ALETHEIA not in reviewers:
        v.append("I1 violated: aletheia (fact-check + veto floor) must be present.")
    if len(reviewers) > CAP:
        v.append(f"cap violated: {len(reviewers)} reviewers > CAP {CAP}.")
    dupes = sorted({r for r in reviewers if reviewers.count(r) > 1})
    if dupes:
        v.append(f"duplicate reviewers: {dupes}.")
    return not v, v


def audit(chosen: list[str], *, content_type: str = "comms", audience: int = 2, risk: int = 2,
          stage: int = 2) -> dict:
    """Drift record: the orchestrator's council vs the deterministic baseline."""
    base = fallback(content_type, audience, risk, stage)
    baseline, picked = set(base["reviewers"]), set(chosen)
    ok, violations = validate(chosen)
    return {"content_type": content_type, "baseline_template": base["template"],
            "baseline_reviewers": sorted(baseline), "chosen_reviewers": sorted(picked),
            "added": sorted(picked - baseline), "dropped": sorted(baseline - picked),
            "invariants_ok": ok, "violations": violations}

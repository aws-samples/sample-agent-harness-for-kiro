#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Polish Loop (the Crucible) score contract and normalizer.

Every reviewer emits, or is normalized to, one 1-5 score contract. The fact-checker (aletheia)
is a categorical verdict engine, so its verdicts map to a derived 1-5 score AND act as a hard
veto: a FALSE or DEPRECATED claim blocks convergence whatever the weighted average says.

Accepted raw reviewer shapes (dicts):
  {"reviewer": "chiron", "dimensions": [{"name", "score", "scale"?=5, "weight"?=1}], "findings": [...]}
  {"reviewer": "aletheia", "verdicts": [{"claim", "verdict": VERIFIED|STALE|UNVERIFIED|DEPRECATED|FALSE}]}
  {"reviewer": "socrates", "severity_findings": [{"severity": CRIT|HIGH|MED|LOW}]}
  {"reviewer": "athena", "areas": [{"area", "verdict": PASS|CONCERN|FAIL}]}
findings: [{"severity": HRI|MRI|improvement, "issue", "fix", "dimension"?, "fingerprint"?}]

A score on another scale (e.g. /4) is rescaled to /5. Scores round to whole points: half points
are false precision on an LLM scale; the loop's hysteresis band absorbs near-threshold noise.

Stdlib only. Called by: utils/polish_loop.py, .kiro/skills/polish-loop/SKILL.md,
tests/test_quality_utils.py

---
type: code
kind: lib
purpose: Score contract and normalizer for the Polish Loop
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/lib]
---
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

GRANULARITY = 1.0
SCALE_MIN, SCALE_MAX = 1.0, 5.0
ALETHEIA_VERDICT_SCORE = {"VERIFIED": 5.0, "STALE": 3.0, "UNVERIFIED": 2.0,
                          "DEPRECATED": 1.0, "FALSE": 1.0}
ALETHEIA_VETO_VERDICTS = {"FALSE", "DEPRECATED"}
REVIEWER_WEIGHTS = {"aletheia": 2.0}
DEFAULT_WEIGHT = 1.0
SEVERITY_RANK = {"HRI": 3, "MRI": 2, "improvement": 1}


def _slugify(text: str, max_words: int = 5) -> str:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return "-".join(words[:max_words]) or "unspecified"


@dataclass
class Finding:
    """One actionable finding from a reviewer."""
    severity: str            # HRI | MRI | improvement
    issue: str
    fix: str
    dimension: str = ""
    fingerprint: str = ""    # stable slug for recurrence (ping-pong) detection

    def __post_init__(self):
        if self.severity not in SEVERITY_RANK:
            self.severity = "improvement"
        if not self.fingerprint:
            self.fingerprint = _slugify(self.issue)


@dataclass
class ScoreRecord:
    """Normalized 1-5 record for one reviewer in one round."""
    reviewer: str
    member_score: float
    weight: float = DEFAULT_WEIGHT
    dimensions: list = field(default_factory=list)
    findings: list = field(default_factory=list)
    veto: bool = False
    veto_reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _norm(x: float) -> float:
    return max(SCALE_MIN, min(SCALE_MAX, round(x / GRANULARITY) * GRANULARITY))


def _finding(f: dict) -> Finding:
    return Finding(severity=f.get("severity", "improvement"), issue=f.get("issue", ""),
                   fix=f.get("fix", ""), dimension=f.get("dimension", ""),
                   fingerprint=f.get("fingerprint", ""))


def normalize_review(raw: dict, *, perishable_unverified: bool = False) -> ScoreRecord:
    """Normalize one raw reviewer output to a ScoreRecord. UNVERIFIED also vetoes when the
    content carries perishable claims (perishable_unverified=True)."""
    reviewer = str(raw.get("reviewer") or "unknown").lower()
    findings = [_finding(f) for f in raw.get("findings", [])]
    weight = REVIEWER_WEIGHTS.get(reviewer, DEFAULT_WEIGHT)

    if reviewer == "aletheia" or "verdicts" in raw:
        verdicts = [str(v.get("verdict", "")).upper() for v in raw.get("verdicts", [])]
        bad = {v for v in verdicts if v in ALETHEIA_VETO_VERDICTS
               or (perishable_unverified and v == "UNVERIFIED")}
        member = _norm(min([ALETHEIA_VERDICT_SCORE.get(v, 2.0) for v in verdicts] or [5.0]))
        return ScoreRecord("aletheia", member, REVIEWER_WEIGHTS["aletheia"],
                           [{"name": "facts", "score": member}], findings, bool(bad),
                           f"aletheia veto: {', '.join(sorted(bad))} claim(s) present" if bad else "")

    if "severity_findings" in raw:
        sev = {str(s.get("severity", "")).upper() for s in raw["severity_findings"]}
        member = (2.0 if sev & {"CRIT", "CRITICAL"} else 3.0 if "HIGH" in sev
                  else 4.0 if sev & {"MED", "MEDIUM"} else 5.0)
        return ScoreRecord(reviewer, _norm(member), weight, [{"name": "risk", "score": member}], findings)

    if "areas" in raw:
        amap = {"PASS": 5.0, "CONCERN": 3.5, "FAIL": 2.0}
        vals = [amap.get(str(a.get("verdict", "")).upper(), 3.0) for a in raw["areas"]]
        member = _norm(sum(vals) / len(vals) if vals else 3.0)
        return ScoreRecord(reviewer, member, weight, [{"name": "structure", "score": member}], findings)

    dims = []
    for d in raw.get("dimensions", []):
        scale = float(d.get("scale", 5) or 5)
        dims.append({"name": d.get("name", "dim"), "score": _norm(float(d.get("score", 0)) * 5.0 / scale),
                     "weight": float(d.get("weight", 1.0))})
    if dims:
        member = sum(x["score"] * x["weight"] for x in dims) / (sum(x["weight"] for x in dims) or 1)
    else:
        member = float(raw.get("member_score", 3.0))
    return ScoreRecord(reviewer, _norm(member), weight, dims, findings)


def aletheia_veto(records: list[ScoreRecord]) -> tuple[bool, str]:
    """(convergence_allowed, reason): False when any aletheia record vetoes."""
    for r in records:
        if r.reviewer == "aletheia" and r.veto:
            return False, r.veto_reason or "aletheia veto active"
    return True, ""


def prioritize_findings(records: list[ScoreRecord], protect_dims: set | None = None) -> list[Finding]:
    """Flatten, dedup by fingerprint, skip protected dimensions, sort HRI > MRI > improvement."""
    protect_dims = protect_dims or set()
    seen, out = set(), []
    for r in records:
        for f in r.findings:
            if f.fingerprint in seen or (f.dimension and f.dimension in protect_dims):
                continue
            seen.add(f.fingerprint)
            out.append(f)
    out.sort(key=lambda f: SEVERITY_RANK.get(f.severity, 1), reverse=True)
    return out

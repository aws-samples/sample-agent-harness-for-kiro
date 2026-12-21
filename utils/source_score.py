#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Source credibility scorer for the Research Loop.

Implements the composite credibility score S from
brain/knowledgebases/research/research-source-weighting.md:

    S = BaseTier + PrimacyMod + RecencyMod + AuthorMod + CorroborationMod
          - BiasPenalty - FabricationPenalty      (clamped to [0, 10])

Deterministic and unit-testable. No network calls (citation existence is a
separate gate: utils/citation_gate.py). Given a claim's source metadata, returns
a numeric score and a verdict label used by the @rl pipeline and aletheia.

Usage:
    from utils.source_score import score_source, Source, verdict_for
    s = Source(tier=1, primary=True, age_days=30, perishable=True,
               named_author=True, independent_corroborations=2)
    result = score_source(s)
    print(result.score, result.verdict)

    # CLI self-check
    python3 utils/source_score.py --demo

Stdlib only. Called by: workflows/research-loop.md, the aletheia agent, tests/test_quality_utils.py

---
type: code
kind: lib
purpose: Source credibility scorer for the Research Loop
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/lib]
---
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import Optional

# --- Base tier weights (from the verified 8-tier hierarchy) ---
BASE_TIER = {
    1: 9.0,   # official vendor docs / peer-reviewed publication
    2: 7.5,   # official vendor blog
    3: 7.0,   # verified vendor Q&A (accepted/verified answer)
    4: 7.0,   # OSS canonical project docs
    5: 5.0,   # reputable engineering blog (named author)
    6: 4.0,   # community tutorial
    7: 2.5,   # forum / Stack Overflow
    8: 0.0,   # AI-generated summary (pointer only, never terminal)
}

# --- Modifier constants ---
PRIMARY_BONUS = 1.0
TERTIARY_PENALTY = 1.0
PERISHABLE_FRESH_BONUS = 0.5      # <= 3 months old
PERISHABLE_STALE_PENALTY = 1.0    # > 3 months old (force re-verify)
NAMED_AUTHOR_BONUS = 0.5
ANON_PENALTY = 0.5
CORROBORATION_BONUS = 1.0         # >= 2 independent sources
CORROBORATION_PRIMARY_BONUS = 1.5  # >= 2 independent PRIMARY sources
VENDOR_MARKETING_PENALTY = 1.0
COMPETITOR_SELFCLAIM_PENALTY = 1.5
CITATION_FABRICATION_PENALTY = 10.0   # fails existence check -> auto-drop
UNFAITHFUL_PENALTY = 5.0              # resolves but does not support the claim

PERISHABLE_FRESH_DAYS = 90


@dataclass
class Source:
    """Metadata for a single source backing a claim."""
    tier: int                              # 1-8 (see BASE_TIER)
    primary: bool = False                  # primary source (vs secondary/tertiary)
    tertiary: bool = False                 # tertiary (aggregator/summary of summaries)
    perishable: bool = False               # claim type is perishable (pricing/quota/GA/etc.)
    age_days: Optional[int] = None         # age of the content in days
    named_author: bool = False
    anonymous: bool = False
    independent_corroborations: int = 0    # count of OTHER independent sources
    corroborations_primary: int = 0        # of those, how many are primary
    vendor_marketing: bool = False
    competitor_selfclaim: bool = False
    citation_resolves: bool = True         # False => fabricated/broken URL
    citation_faithful: bool = True         # resolves but does not support the claim


@dataclass
class ScoreResult:
    score: float
    verdict: str
    components: dict = field(default_factory=dict)
    auto_dropped: bool = False


def _clamp(x: float, lo: float = 0.0, hi: float = 10.0) -> float:
    return max(lo, min(hi, x))


def score_source(src: Source) -> ScoreResult:
    """Compute the composite credibility score S and its verdict.

    Called by: workflows/research-loop.md, the aletheia agent
    """
    comp: dict = {}

    # Fabrication is terminal: a URL that does not resolve is auto-dropped.
    if not src.citation_resolves:
        comp["fabrication"] = -CITATION_FABRICATION_PENALTY
        return ScoreResult(score=0.0, verdict="UNVERIFIED",
                           components=comp, auto_dropped=True)

    base = BASE_TIER.get(src.tier, 0.0)
    comp["base_tier"] = base
    total = base

    # Primacy axis
    if src.primary:
        total += PRIMARY_BONUS
        comp["primacy"] = PRIMARY_BONUS
    elif src.tertiary:
        total -= TERTIARY_PENALTY
        comp["primacy"] = -TERTIARY_PENALTY

    # Recency (only meaningful for perishable claims)
    if src.perishable and src.age_days is not None:
        if src.age_days <= PERISHABLE_FRESH_DAYS:
            total += PERISHABLE_FRESH_BONUS
            comp["recency"] = PERISHABLE_FRESH_BONUS
        else:
            total -= PERISHABLE_STALE_PENALTY
            comp["recency"] = -PERISHABLE_STALE_PENALTY

    # Author authority
    if src.named_author:
        total += NAMED_AUTHOR_BONUS
        comp["author"] = NAMED_AUTHOR_BONUS
    elif src.anonymous:
        total -= ANON_PENALTY
        comp["author"] = -ANON_PENALTY

    # Corroboration / triangulation
    if src.corroborations_primary >= 2:
        total += CORROBORATION_PRIMARY_BONUS
        comp["corroboration"] = CORROBORATION_PRIMARY_BONUS
    elif src.independent_corroborations >= 2:
        total += CORROBORATION_BONUS
        comp["corroboration"] = CORROBORATION_BONUS

    # Bias penalties
    if src.vendor_marketing:
        total -= VENDOR_MARKETING_PENALTY
        comp["vendor_marketing"] = -VENDOR_MARKETING_PENALTY
    if src.competitor_selfclaim:
        total -= COMPETITOR_SELFCLAIM_PENALTY
        comp["competitor_selfclaim"] = -COMPETITOR_SELFCLAIM_PENALTY

    # Unfaithful citation (resolves but does not support the claim)
    if not src.citation_faithful:
        total -= UNFAITHFUL_PENALTY
        comp["unfaithful"] = -UNFAITHFUL_PENALTY

    score = _clamp(total)
    return ScoreResult(score=score, verdict=verdict_for(src, score),
                       components=comp, auto_dropped=False)


def verdict_for(src: Source, score: float) -> str:
    """Map a composite score + source properties to a verdict label.

    Non-negotiables enforced here:
      - "confirmed"/VERIFIED-high requires >= 1 primary source.
      - N=1 (single source, no corroboration) never exceeds LIKELY.

    Called by: score_source
    """
    total_independent = src.independent_corroborations
    single_source = total_independent == 0

    # STALE trumps a numeric pass for perishable-but-old content.
    if src.perishable and src.age_days is not None and src.age_days > PERISHABLE_FRESH_DAYS:
        return "STALE"

    if score >= 8.0 and (src.primary or src.corroborations_primary >= 1):
        return "VERIFIED-high"
    if score >= 6.0:
        # single-source cap: never assert verified without corroboration
        return "LIKELY" if single_source else "VERIFIED-med"
    if 4.0 <= score < 6.0:
        return "LIKELY"
    return "UNVERIFIED"


def _demo() -> None:
    cases = [
        ("Official vendor docs, primary, fresh, corroborated",
         Source(tier=1, primary=True, perishable=True, age_days=30,
                named_author=True, independent_corroborations=2,
                corroborations_primary=2)),
        ("Random anon blog, single source",
         Source(tier=6, anonymous=True)),
        ("Vendor blog marketing, single",
         Source(tier=2, vendor_marketing=True)),
        ("Stale pricing claim (tier1 but 200d old)",
         Source(tier=1, primary=True, perishable=True, age_days=200)),
        ("Fabricated URL (auto-drop)",
         Source(tier=1, primary=True, citation_resolves=False)),
    ]
    for label, s in cases:
        r = score_source(s)
        drop = " [AUTO-DROP]" if r.auto_dropped else ""
        print(f"{label:45} S={r.score:4.1f}  {r.verdict}{drop}")


def main() -> None:
    """CLI: --demo prints worked examples."""
    ap = argparse.ArgumentParser(description="Source credibility scorer (Research Loop)")
    ap.add_argument("--demo", action="store_true", help="Run demonstration cases")
    args = ap.parse_args()
    if args.demo:
        _demo()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()

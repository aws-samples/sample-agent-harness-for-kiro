---
date: 2026-09-15
type: reference
domain: agentic
topic: source-weighting
pii: none
status: active
verify_by: 2026-Q1
tags:
  - type/reference
  - domain/agentic
  - topic/source-weighting
  - topic/fact-checking
  - project/harness
  - scope/research-loop
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Research Source Weighting and Fact-Checking

Credibility scoring, source triangulation, and independent fact-checking methodology
for the harness's Research Loop. Extends the 8-tier hierarchy in
[[06_research_methodology]] with an orthogonal primacy axis and
automated-fact-check (AFC) controls. Distilled 2026-09-15.

## Composite credibility score

```
S = BaseTier + PrimacyMod + RecencyMod + AuthorMod + CorroborationMod
      - BiasPenalty - FabricationPenalty        (clamped to [0, 10])
```

### Base tier (from the verified 8-tier hierarchy)

| Tier | Source type | Base weight |
|------|-------------|-------------|
| 1 | Official vendor docs / peer-reviewed publication | 9.0 |
| 2 | Official vendor blog | 7.5 |
| 3 | Verified Q&A (re:Post verified) | 7.0 |
| 4 | OSS canonical project docs | 7.0 |
| 5 | Reputable engineering blog (named author) | 5.0 |
| 6 | Community tutorial (Medium, Dev.to) | 4.0 |
| 7 | Forum / Stack Overflow | 2.5 |
| 8 | AI-generated summary | 0.0 (pointer only, never terminal) |

### Modifiers

| Modifier | Value |
|----------|-------|
| Primary source | +1.0 |
| Tertiary source | -1.0 |
| Perishable claim <= 3 months old | +0.5 |
| Perishable claim > 3 months old | -1.0 (force re-verify) |
| Named author | +0.5 |
| Anonymous | -0.5 |
| >= 2 independent sources | +1.0 |
| >= 2 independent PRIMARY sources | +1.5 |
| Vendor marketing tone | -1.0 |
| Competitor self-claim | -1.5 |
| **Citation fails existence check** | **-10.0 (auto-drop)** |
| Resolves but unfaithful to claim | -5.0 |

## Verdict gates

| Score / condition | Verdict | Action |
|-------------------|---------|--------|
| S >= 8.0 with >= 1 primary | VERIFIED-high | Cite directly |
| S 6.0-7.9 | VERIFIED-med | Attribute ("According to...") |
| S 4.0-5.9, single source | LIKELY | Hedge |
| S < 4.0 or No-Evidence-Indicator | UNVERIFIED | Abstain |
| Refuted by a primary source | FALSE | State false |
| Recency trip | STALE | Flag date |
| Feature sunset | DEPRECATED | Flag |
| Unresolved conflict | CONFLICTED | Present both sides |

## Non-negotiables

1. A claim is "confirmed" ONLY when traced to a PRIMARY source.
2. N=1 (single source) never exceeds "likely."
3. Every verdict row carries `claim | verdict | S | source(title,URL,date,tier,primacy) | evidence snippet`. **No evidence snippet = no verdict** (FEVER rule) [arXiv 1809.01479, 2019, T1].
4. Conflict-resolution ladder: tier -> primacy -> recency -> CONFLICTED.

## Independent fact-checking pipeline (how AFC works)

Automated fact-checkers (FEVER-lineage) run four steps the harness's aletheia can implement:

1. **Claim extraction**: decompose the draft into atomic, checkable claims.
2. **Evidence retrieval**: for each claim, retrieve supporting/refuting passages.
3. **Stance / entailment classification**: SUPPORTS / REFUTES / NOT-ENOUGH-INFO.
4. **Verdict + confidence + citation**: attach the evidence snippet to the verdict.

Key discipline: the fact-check is a SEPARATE pass reading claims-vs-sources, not the
same agent that wrote the synthesis (trajectory hallucinations hide in end-to-end flows).

## Bias, AI-content, and fabrication controls

- **Source bias**: down-weight vendor-marketing and competitor self-claims; require
  independent corroboration for competitive claims (verify BOTH vendors' current docs).
- **AI-generated content**: Tier 8; never terminal; used only as a pointer to a real source.
- **Citation fabrication**: existence gate (HEAD + Wayback) before synthesis; a URL that
  fails to resolve is auto-dropped, never laundered into the report. Agent citation
  hallucination is a measured 3-13% risk [arXiv 2604.03173, 2026, T1].
- **Single-source laundering**: a triangulation tracker records source-origin per claim
  so the same origin cited twice is not mistaken for two independent sources.

## Top OSS patterns to steal (research-agent strip-mine)

All MIT/Apache-2.0 (safe to adapt code); khoj is AGPL (patterns only, no code copy).

| # | Pattern | Source repo | License | Reusability for the harness |
|---|---------|-------------|---------|---------------------|
| 1 | Port config schema (units=5, iterations=6, react=10, content=50k, 4 model roles) | open_deep_research | MIT | Most useful single idea to borrow -> `config/research-loop.yaml` |
| 2 | clarify->brief->supervisor->parallel->compress->report backbone | open_deep_research | MIT | Instantiate on pantheon, no new framework |
| 3 | Bounded reflect->gap->gap-query recursion | local-deep-researcher | MIT | The iteration engine; socrates drives gap detection |
| 4 | Explicit breadth x depth params (learnings + follow-ups as recursion context) | dzhng/deep-research | MIT | User-facing "how wide / how deep" control |
| 5 | Per-source summarize + source-track; corroboration by frequency | gpt-researcher | Apache-2.0 | Substrate for provenance + N-source rule |
| 6 | Hybrid multi-retriever in one run (web + brain + MCP simultaneously) | gpt-researcher | Apache-2.0 | Fan out brain search + docs store + chat search |
| 7 | Perspective-guided question asking + simulated-expert dialogue | STORM | MIT | hermes<->socrates follow-up loop |
| 8 | Per-role model tiering (cheap for query-gen, strong for grounded writing) | STORM + gpt-researcher | mixed | cost varies by model and depth, measure your own runs |
| 9 | Ship as a Kiro skill with config-driven depth/breadth | gpt-researcher (Claude Skill) | Apache-2.0 | Fits the harness skill+workflow dispatch |
| 10 | LLM-as-judge eval harness (RACE-style, small golden set) | open_deep_research (Deep Research Bench) | MIT | Prevents regressions; feeds recursive-learn |

## Sources

- 8-tier hierarchy: [[06_research_methodology]]. In-repo, T0.
- FEVER / UKP-Athene fact verification: arXiv 1809.01479, 2019, T1.
- Citation URL hallucination (3-13%): arXiv 2604.03173, 2026, T1.
- HyDE: arXiv 2212.10496, 2022-12, T1.
- open_deep_research: github.com/langchain-ai/open_deep_research, MIT.
- local-deep-researcher: github.com/langchain-ai/local-deep-researcher, MIT.
- dzhng/deep-research: github.com/dzhng/deep-research, MIT.
- gpt-researcher: github.com/assafelovic/gpt-researcher. Apache-2.0.
- STORM: arXiv 2402.14207, 2024-04, T1.

**Perishable (verify_by 2026-Q1):** the HyDE precision lift (see arXiv 2212.10496 for the
measured figures; this kit quotes none) and the 3-13% citation-hallucination rate.

## Related

- [[agentic-research-systems]]
- [[recursive-learning-agents]]
- [[06_research_methodology]]

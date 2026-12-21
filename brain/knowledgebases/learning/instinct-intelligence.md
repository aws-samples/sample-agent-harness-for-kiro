---
date: 2026-09-18
modified: 2026-11-10
type: reference
tags:
  - type/reference
  - scope/intelligence-layer
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Instinct intelligence and graph toolkit

How the harness curates learned instincts on merit and data (not an arbitrary cap), and how to
investigate the brain and skills as a graph. The runnable minimal version ships in
`learning/` (see its README).

## The instinct pipeline (end to end)

```
session-start hook -> learning/state/pending/*.json        [analyzer output]
   -> promote.process_pending()        [MERIT GATE]
       merit = additive(novelty, freq (damped), recency, hit_rate)
       accept | reinforce-nearest | reject   -> audit log
   -> consolidate()                    [DATA-DRIVEN SIZING, proposal-only]
       dedup + clustering + diversity prune -> merge proposals
   -> engineering review               [HUMAN GATE] applies approved proposals
```

- **Canonical schema** (`learning/schema.py`): the one lossless parser and writer for
  `learned/*.md`. It preserves curated `## Category` sections and the Auto-Learned
  `Do` / `Don't` / `Confidence` fields byte for byte. Why: one schema module with a round-trip test
  gives every reader the same active count and keeps the curated sections intact on every write.
- **Merit gate:** additive, so a new instinct with frequency 0 is not auto-rejected; no cold-start bypass (nothing promotes without an explicit per-item approval); frequency damped as `count/(count+5)` so repeats cannot self-promote.
  Every decision is logged.
- **Data-driven sizing:** semantic dedup, a scale-gated clustering bake-off only when the set is
  large enough (n >= 150), and an MMR diversity prune. Cluster on `trigger :: Do`, not on the
  trigger alone (one trigger can host distinct patterns). Proposal-only; it never writes.

## Embedding tiers
- A small offline embedding model is the always-available floor.
- A larger hosted embedding model can be used offline in batch, cached by (model, dim, sha256),
  falling back to the floor on any error. Never on the session-start hot path.
- `similarity(a, b)` guards dimension mismatch (vectors of different sizes are never compared).
- The kit ships a keyword-overlap fallback (`learning/embed.py`) so the loop runs with zero
  dependencies.

## Graph interpretation (optional, NetworkX)
A read-only query surface over the vault link graph:
- `neighbors`, `ego`, `shortest_path`: traversal
- `centrality(kind=degree|betweenness|pagerank)`: hubs
- `communities()`: Louvain; `taxonomy_agreement()` reports how well communities match the folder
  taxonomy (observational only, not fed into merit or consolidation)
- `orphans()`: brain gaps; `semantic_drift()`: notes close in embedding space but unlinked
  (missing wikilinks)

## Where it is wired
- **Session start:** an instinct health line and a graph summary in the briefing.
- **Session-start hook:** the merit gate runs on pending analyzer output (when the loop is on).
- **Engineering review:** the human-gated apply path for consolidation proposals.

## Validated (method)
An independent panel judged a before/after consolidation. Round 1 failed on a veto and caught a
real schema regression (Do lines dropped); after the fix, round 2 passed with a checksum-identical
set. Honest finding: the set had zero true duplicates, so the target stayed at its size, with no
forced shrink. Lesson: let the data set the size.

## Known future work
- Low-value auto-learned co-occurrence entries ("consider running X first") are a value-prune
  candidate (low value is not the same as duplicate): a separate, deliberate pass.
- Community detection stays observational until it earns trust.

## Related
- `learning/README.md` (the runnable loop) · [[recursive-learning-agents]] · [[corpus-clustering-graph-intelligence]]

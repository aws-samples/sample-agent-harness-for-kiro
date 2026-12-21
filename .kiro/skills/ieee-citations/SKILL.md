---
name: ieee-citations
description: 'Add IEEE-style inline references to any harness document and enforce that every assertion is referenced. Use when: ''cite this'', ''add references'', ''IEEE references'', ''reference this doc'', ''citation gate'', ''every claim needs a source'', or when building any reference-grade deliverable (customer proposals, bid responses, technical reports). Author with [@id] pointing at a CSL-JSON store; the engine renders IEEE-numbered [n] + a References list via pandoc+citeproc and GATES on unreferenced perishable assertions. Source tiers: AWS official docs > AWS blog w/ sample code > AWS GitHub samples > your own citable docs.'
metadata:
  agent: zeus
  pii: none
  tags:
  - type/skill
  - topic/citations
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# ieee-citations: every assertion referenced

Bakes the "no unreferenced claim" rule into the harness. Engine `utils/citations.py`; style
`knowledgebases/ieee-citation-style.md`; CSL `config/csl/ieee.csl`.

## When to use
Any reference-grade deliverable where facts must be sourced: customer proposals and bid responses, technical
reports, compete docs, blogs.

## The reference store (CSL-JSON)
One JSON array per project, e.g. `web_reports/<project>/references.json`. Each entry:
`id, type, title, URL, note` (tier the source in `note`). Tiers, highest->lowest:
1. AWS official docs · 2. AWS blog w/ sample code · 3. AWS GitHub samples ·
4. your own documentation you are allowed to cite. **More + higher-tier refs per claim = stronger.**

## Author
Write the claim, then cite: `AgentCore Runtime runs in the customer account [@agentcore-runtime-docs].`
Several refs on one claim: `... [@a] [@b] [@c]`. Add each `id` to the store.

## Gate (run before showing or shipping a scored submission)
```
python3 utils/citations.py gate <doc.md> --store <refs.json>
```
Exit 1 if any perishable assertion (GA/region/price/limit/capability) has no `[@ref]`, or any
cited id is missing. Fix by adding the reference (research it first: official source), never by
deleting the claim's evidence need.

## Render (IEEE numbered [n] + References list)
```
python3 utils/citations.py render <doc.md> --store <refs.json> --out <doc.html>
```
pandoc+citeproc assigns `[1]`,`[2]` in first-appearance order and appends the numbered list.

## Rules
- NEVER hand-number: the engine owns numbering.
- NEVER cite a source you have not read (steering Rule 11); the store `note` records tier + download date.
- Perishable facts still carry their own `(re-verify)` flag in addition to the reference.

## Related
- `utils/citations.py` (optional, not shipped)

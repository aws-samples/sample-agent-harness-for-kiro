---
date: 2026-01-15
type: moc
pii: none
example: true
account: Example Corp
engagement: agentic-triage-pilot
raw_data_dir: data/example-corp/ (gitignored)
tags:
  - type/example
  - record/workspace-map
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Engagement workspace: Example Corp agentic triage pilot

## The ask (digest)
Pilot agent-drafted invoice triage for one business unit; decide on expansion by 2026-03.

## Per-requirement answers
| # | Requirement | Answer | Evidence | Status |
|---|-------------|--------|----------|--------|
| 1 | Human approval on every routing decision | approval surface in the pilot UI | [[document-distill]] | answered |
| 2 | Per-unit cost reporting | partial workaround; feature request filed | [[customer-request]] | open |

## Open questions
1. Latency budget at the enrichment step (owner: customer architect).

## Timeline
- 2026-01-15 kickoff · 2026-02-01 pilot report due · 2026-03-01 expansion decision

## Sources
- Meetings: `meeting-notes/<date>-<slug>.md` (synthetic)
- Raw customer data stays in the gitignored `raw_data_dir`; only this map is linkable.

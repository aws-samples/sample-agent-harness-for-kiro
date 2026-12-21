---
date: 2026-01-15
type: readme
pii: none
example: true
tags:
  - type/example
  - scope/brain
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Record-type examples

One synthetic example per record type the harness writes, so you can see the shape without any
real data. People are roles ("a teammate", "the customer architect"); the company is Example Corp.

| # | File | Record type | Written by | Read by |
|---|------|-------------|------------|---------|
| 1 | `session-digest.md` | session digest | a session-ingest job (prompts + decisions from CLI transcripts) | session resume, weekly report |
| 2 | `session-summary.md` | session summary | end-of-session workflow (EOS) | next session start (SOS) |
| 3 | `engagement-log.md` | engagement log / field insight | field-insight workflow | weekly and monthly reports |
| 4 | `customer-request.md` | customer request | request-tracking workflow | feature-request card, reports |
| 5 | `feature-request-card.md` | feature-request mirror of an external tracker | tracker sync | request card, account reviews |
| 6 | `document-index.md` | document index | document indexer | brain search, research loop |
| 7 | `document-distill.md` | document distill | research loop distill step | drafting agents |
| 8 | `deck-card.md` | deck card | deck library ingest | presentation builder |
| 9 | `verified-distill.md` | verified distill (dated sources) | research loop + fact-check | customer drafts |
| 10 | `ground-truth-from-code.md` | ground truth from code | code-reading research | design reviews |
| 11 | `workspace-map.md` | engagement workspace map (MOC) | you, per engagement | every workflow on that engagement |
| 12 | `team-digest.md` | team digest with cross-reference | a team-digest routine you write | weekly report |
| 13 | `audit-report.md` | read-only system audit | gap analysis / verification workflows | backlog refresh |
| 14 | `second-runtime-wrapper.md` | thin wrapper that runs a workflow in a second agent runtime | you | the second runtime |
| 15 | `attested-computation.md` | attested computation card | attestation gate | reports that cite the number |
| 16 | `service-knowledge-card.md` | service knowledge card with `verify_by` | research loop | drafting agents |
| 17 | `pulses/` | generated pulses (calendar, mail, chat, task radar, docs, source health) plus an optional brain-health self-audit | the brain sync | session start; `source-health.md` is read by the session-start hooks |

Rules every real record follows: frontmatter per [[frontmatter-contract]]; no tracker IDs or
customer names in filenames; provenance fields (`source`, `distilled_at`, `verify_by`,
`generated`) kept, because they are part of the design.

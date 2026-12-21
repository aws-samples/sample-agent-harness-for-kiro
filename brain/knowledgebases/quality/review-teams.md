---
date: 2026-09-15
type: reference
tags:
  - type/reference
  - scope/agents
  - topic/review-teams
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Review teams: first-class councils

The harness has a family of named review and creation teams. They are peers; none replaces another.
The orchestrator (zeus) picks the right team for the job. This is the routing reference.

## The teams

| # | Team | Skill | What it does | Passes | Iterates? | Auto-fixes? |
|---|------|-------|--------------|--------|-----------|-------------|
| 1 | **The Crucible** | polish-loop (PL) | Iterative scored review and fix loop; dynamic council; converges to a tiered threshold | dynamic (2-6) | yes | yes, between rounds |
| 2 | **The communication gate** | communication-gate (CG) | 4-stage outbound comms review | hermes -> aletheia -> chiron -> themis | no | no |
| 3 | **The three-lens re-check** | triumvirate (TRI) | 3-stage parallel judgment for revising a draft | aletheia + chiron + themis | no | no |
| 4 | **The technical review** | review-conclave (RC) | 5-stage technical or design review | socrates + hermes -> aletheia + athena -> themis | no | no |
| 5 | **The creative pipeline** | creative-forge | Creative production (build content) | hermes -> calliope -> athena -> zeus | no | n/a (creates) |
| 6 | **The harness engineering review** | retro-engineering-review (RE-ENG) | Engineering review of changes to the harness itself (hooks, agents, steering) | hermes + daedalus -> athena -> socrates + daedalus + hestia + aletheia -> themis | partial | yes, human-gated |

## When to use which

| # | Situation | Team |
|---|-----------|------|
| 1 | "Refine this until it is ready": iterate and auto-fix to a bar | The Crucible |
| 2 | Fresh outbound email or message, one thorough pass | The communication gate |
| 3 | Revising a draft that already has context, quick three-lens re-check | The three-lens re-check |
| 4 | Technical doc, design or architecture challenge plus premortem | The technical review |
| 5 | Create content (blog, doc, deck) from a brief | The creative pipeline |
| 6 | Change the harness itself (hooks, agents, steering, prompts) | The harness engineering review |

Rule of thumb: single-pass review -> communication gate, three-lens re-check or technical review. Iterate to
polish with auto-fix -> the polish loop. Create -> creative pipeline. Change the harness -> harness engineering review.

## The Crucible's reviewer roster (dynamic council)

Each reviewer owns one set of dimensions and is pulled in by context.

| # | Reviewer | Lens | When |
|---|----------|------|------|
| 1 | aletheia | facts (veto floor) | always |
| 2 | aristarchus | line edit (concision, clarity, rhythm, transitions, voice) | any prose |
| 3 | chiron | impact and strategy framing | leadership or customer audience |
| 4 | themis | executive readiness | leadership audience |
| 5 | socrates | adversarial, premortem | high stakes |
| 6 | orpheus | narrative craft | blog, report, keynote |
| 7 | pistis | accessibility, plain and inclusive language | customer, public, visual |
| 8 | apelles | visual and data-viz | deck, web report |
| 9 | echo | audience advocate (the reader's voice) | customer or leadership |
| 10 | athena | structure and architecture | structural or system |
| 11 | prometheus | code | source, IaC |

Fixers: calliope (comms), clio (reports), prometheus (code), athena then daedalus (visual and web).

## Related
- [[agent-orchestration]]: full pipeline matrix
- [[evaluation-methodology]]: gates before grades

---
date: 2026-09-15
type: workflow
acronym: PL
team_name: The Crucible
tags:
- type/workflow
- status/active
- polish-loop
agents:
  primary: zeus
  pipeline:
  - zeus
  - aletheia
  - aristarchus
  - chiron
  - themis
  - socrates
  - orpheus
  - pistis
  - apelles
  - athena
  - prometheus
  - calliope
  - clio
  - daedalus
  - hermes
pii: none
tier: quality
needs: []
description: Scored review + fix loop with a reviewer council until every member clears the bar.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# PL: the polish loop (the Crucible)

Iterative, dynamically-composed, scored review+fix loop. zeus selects the reviewer council for
the artifact's context, runs scored deep-dive reviews, a fixer implements the recommendations, the
SAME reviewers re-score, and it iterates until every member AND the overall clear the (tiered,
overridable) threshold. Systemic findings feed the brain learning loop.

## Execution
1. Read and execute `.kiro/skills/polish-loop/SKILL.md` (full procedure).
2. zeus picks the reviewer council for the artifact, starting from the default council that
   `utils/polish_select.fallback(...)` returns for the content type and stakes, and says why it
   added or dropped anyone. Three rules always hold, and `utils/polish_select.validate(...)`
   checks them: aletheia (fact-check, with a veto) always sits on the council, the council has
   at most 7 reviewers, and nobody is listed twice.
3. Drive `utils/polish_loop.run_polish_loop(...)` with subagent-backed `review_fn` / `fix_fn`.
4. Present the scorecard + final artifact; escalate CONTESTED items and non-convergence to the human.

## Other review workflows (not replaced)
The other review workflows run once: the communication gate (`communication-gate`), the
three-lens re-check (`triumvirate`), the technical review (`review-conclave`) and the harness
engineering review (`retro-engineering-review`); the creative pipeline (`creative-forge`) builds
content. Use the polish loop when you want to iterate until the work clears the bar, with fixes
between rounds; use a single-pass review when one review is enough.

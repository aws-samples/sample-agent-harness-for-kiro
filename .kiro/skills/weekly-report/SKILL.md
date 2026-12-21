---
name: weekly-report
description: 'Generate the evidence-backed weekly report. Use when: ''weekly report'', ''WR'', ''friday report''. Mandatory sourcing stage with a coverage ledger, sequential review pipeline, deterministic present-gate before the draft is shown, and post-capture of the user''s edits for recursive learning.'
metadata:
  agent: clio
  pipeline: zeus (sourcing) -> clio -> aletheia -> socrates -> chiron -> aletheia -> themis -> present-gate -> user -> post -> capture
  pii: none
  connectors: [chat, mail-calendar, tasks]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Weekly report

## Pre-execution
Read `references/weekly-report.md` (the workflow) and `skill-rules.md` (the rules). Create a TODO
list with every step. The TODO list and the pipeline artifact are the proof the workflow ran.

## Execution
1. **Sourcing stage** (blocks drafting): calendar, people pre-resolution, all-folder mail,
   chat, field-insight log, seed stickies, then the per-account coverage ledger. Every ledger row
   needs a hard disposition.
2. **Draft** via clio with the bundle.
3. **Review** in sequence: aletheia, socrates, chiron, aletheia again, themis. Each stage is
   recorded in `tmp/weekly-pipeline-W{N}.md`.
4. **Present-gate**: `utils/verify_weekly.py` on the exact text must PASS before the user sees it.
5. **Post** only on explicit approval, through the outbound hook.
6. **Post-capture**: diff posted vs drafted text into the retro queue.

## Quality bar
Every bullet passes the actor test, the role attribution test and the source trace. Dates carry
verified day names. No aliases in the body. No asks section unless requested.

## Related
- `references/insight-categories.md`: write-up structure for wins, setbacks, trends, blockers.
- `polish-loop`, `verification-gate`, `learn`.

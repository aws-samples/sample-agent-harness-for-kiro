---
name: present-ready
description: 'Ready-gate + dual-publish an existing HTML deck. Use when: ''PRDY'', ''ship-check this deck'', ''is this deck ready'', ''ready-gate'', ''take this deck through the gates'', ''prep this deck to publish''. Runs the ladder (regen teleprompter -> notes -> accuracy/VERIFY -> sync -> export) and prints a PASS/FAIL table; --publish chains the draft-first dual publish (personal page + Customer A docs store). Any FAIL refuses publish. Records a feedback event for the self-improving loop.'
metadata:
  agent: athena
  pipeline: athena
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# PRDY: Presentation Ready-Gate

One command to take an EXISTING HTML deck from "done" to "verified + published to both targets".
The gate the PRESENT program chains: build (PP) -> **ready-gate (PRDY)** -> live on both targets.

## Execution
1. Read and execute `references/present-ready.md` (the full workflow).
2. Engine: `python3 utils/present_ready.py <deck-dir|slug> [--publish] [--yes] [--no-export]`.
3. The ladder: REGEN teleprompter -> NOTES present -> ACCURACY (`verify_html_deck` + VERIFY list)
   -> SYNC (`validate_slides`) -> EXPORT (PDF/thumb). Any FAIL = not ready, publish refused.
4. On PASS, `--publish` chains `publish_slides.py --deck <slug> --deploy --docs-store` (draft-first).
5. Every run records a feedback event (`utils/present_feedback.py`) so the system learns which decks
   repeatedly WARN/FAIL and what to improve: see `knowledgebases/presentation-feedback.md`.

## Related
- `knowledgebases/present-program.md`: the program MOC
- `knowledgebases/html-presentation-playbook.md`: the craft + footguns
- `presentation-builder` (PP): authoring · `presentation-visuals`. The design system

---
date: 2026-10-06
type: workflow
acronym: PRDY
aliases:
- ship-check the deck
- is this deck ready
- ready-gate
- present ready
- take this deck through the gates
- prep this deck to publish
tags:
- type/workflow
- domain/presentation
- status/active
agents:
  primary: zeus
  pipeline:
  - zeus
pii: none
tier: build
needs:
- docs-store
description: Ready-gate and publish an HTML deck; any FAIL refuses publish.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# PRDY: Presentation Ready-Gate

One command to take an existing HTML deck through the full "is this customer-ready?" ladder and
(on pass) publish it to BOTH targets. The single entry point the PRESENT program was missing:
build and review were separate steps; PRDY chains the gates and the dual publish.

## Trigger
Say **PRDY**, "ship-check this deck", "is this deck ready", "ready-gate this deck", or
"take this deck through the gates".

## Engine
`utils/present_ready.py`: runs the ladder, prints a PASS/FAIL readiness table, exits 1 on any FAIL.

## The ladder (in order)
1. **REGEN**: regenerate the teleprompter from the slides with your teleprompter generator
   (notes can't be stale). Skipped (WARN) only if the deck has no notes.
2. **NOTES**: every slide has `data-notes` (so the teleprompter actually works). Zero notes = FAIL.
3. **ACCURACY**: `verify_html_deck.py` mechanical gate (channel/count/count-up/offline/citations).
   Its region/GA/pricing **VERIFY list** is always printed and MUST be resolved before a customer
   share (advisory: never a hard FAIL, but do not skip it for a customer deck).
4. **SYNC**: `validate_slides.classify_sync` confirms deck + teleprompter share a sync channel.
5. **EXPORT**: your slide-by-slide export script produces the PDF + thumbnail (proves it renders; the shareable artifact).

Any **FAIL** => NOT ready (exit 1) and publish is refused. **WARN** never blocks.

## Usage
```bash
# gate only: report readiness, publish nothing
python3 utils/present_ready.py <deck-dir|slug>

# gate, then on PASS dual-publish (personal page + team docs store), draft-first
python3 utils/present_ready.py <deck> --publish

# publish without the docs store confirm prompt (automation)
python3 utils/present_ready.py <deck> --publish --yes

# faster gate (skip the PDF export step)
python3 utils/present_ready.py <deck> --no-export
```

## What `--publish` chains
On a PASS it calls `publish_slides.py --deck <slug> --deploy --docs-store`, which:
- refreshes the teleprompter + `presentation.meta.yaml`,
- pushes the live deck to the personal page (S3/CloudFront),
- exports the PDF + thumbnail,
- uploads to team docs store `28 - Presentations/<slug>/` (**draft-first**: previews the file list
  and waits for confirm unless `--yes`),
- refreshes the capability manifest.

## Steps (what zeus does)
1. Resolve the deck (path or slug under `$DECKS_HOME/`).
2. Run `present_ready.py <deck>` and present the readiness table verbatim.
3. If any gate FAILED, STOP and surface the fix (e.g. "no notes: author them first", "regen the
   teleprompter"). Do not publish.
4. If a customer deck, surface the VERIFY list and get the human to confirm each region/GA/pricing
   claim is current (Brain Trust Rule).
5. On the user's go, run with `--publish` (draft-first); confirm the docs store file list before the write.
6. Report the live URLs (personal page + the docs store folder).

## Related
- `knowledgebases/present-program.md`: the program MOC (the whole system)
- `knowledgebases/html-presentation-playbook.md`: the craft + footguns
- `presentation-builder` (PP): authoring a deck

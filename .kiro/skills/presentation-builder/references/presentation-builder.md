---
date: 2026-04-15
type: workflow
acronym: PP
aliases:
- build a deck
- create slides
- make a presentation
- presentation builder
tags:
- type/workflow
- status/active
agents:
  primary: athena
  pipeline:
  - athena
  - aletheia
  - apelles
  - themis
pii: none
tier: build
needs:
- docs-store
description: 'Build a deck: brief, approved outline, build (PowerPoint or HTML), Polish Loop review, verify.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Presentation Builder (PP)

## Trigger
"PP", "build a deck", "create slides", "make a presentation".

Build a slide deck from a short brief. athena (design and presentation specialist) designs the
outline and agrees it with the user before anything is built.

## Rules for the whole run
- Create a TODO list with every step below. Mark each step done as you finish it, or N/A with the reason. The TODO list is the proof the workflow ran.
- Build only from an approved outline.
- Every fact on a slide has a source in the speaker notes. Perishable facts (prices, regions,
  feature status, limits) are checked against a live official source today.
- Uploading or sending the deck is outbound: propose the destination and wait for "send it".

## Before you start
The kit ships no deck generator. Pick one of these in step 1:

- **PowerPoint**: a short Python script using `python-pptx` (`pip install python-pptx==1.0.2`, or the
  version you have tested). Start from your own `.pptx` template if you have one.
- **HTML deck**: one self-contained HTML file, one `<section>` per slide, no build step. See the
  `presentation-visuals` skill for layout and motion rules.

## Steps

### 1. Brief

Collect these from the user, asking only for what is missing. Topic and audience are the
minimum.

1. Topic and the 2-5 key messages.
2. Audience: who is in the room, and what they should do afterwards.
3. Length: number of slides or minutes (default 10-15 slides).
4. Format: PowerPoint or HTML.
5. Template or style: the user's template, or a plain default.
6. Source material: documents, notes or links to build from. Fetch shared files with the
   docs-store connector.

If there is source material, read it and convert it to markdown first. Note where each fact
came from. You need that in the speaker notes. Search your own notes too:

```bash
python3 tools/brain_search.py "<topic>" --limit 10
```

### 2. Outline (approval gate)

athena writes the outline as a list, one entry per slide:

- slide number and type (title, agenda, section, bullets, two-column, diagram, closing)
- headline: one sentence that states the point of the slide
- 3-6 bullets, at most 8 words each
- speaker notes, with the source for every fact on the slide

Show the outline to the user. **Do not build until the user says "do it".**

### 3. Build

Build from the approved outline only.

- **PowerPoint**: write a small script, for example `build_deck.py`, that opens the template (or
  a blank `Presentation()`), adds one slide per outline entry, fills the title and body
  placeholders, and writes the speaker notes. Keep the outline in a separate JSON or YAML file so
  you can rebuild after edits. Have the same script write every slide's title, bullets and notes
  to `deck.txt`, one block per slide.
- **HTML**: one file, one `<section>` per slide, speaker notes in a `data-notes` attribute or a
  hidden `<aside>`. Content must be visible without JavaScript. Respect
  `prefers-reduced-motion`. Produce `deck.txt` by stripping the tags from the file, for example
  with Python's standard `html.parser`, keeping the notes.

Save it under a dated name, for example `decks/<topic-slug>-YYYY-MM-DD.pptx`.

### 4. Review (Polish Loop)

Run `deck.txt` and the outline through `polish-loop`. `utils/polish_select.py` picks the
council; run `python3 -c "from utils.polish_select import fallback; print(fallback('deck'))"`
from the harness home to see it. For a deck it returns the WEB-REPORT council: aletheia
(fact-checker), athena, apelles (visual reviewer), pistis (plain-language reviewer), sappho
(humanizer) and themis (executive reviewer), with athena as fixer and a threshold of 4.5. If
you change the council, check it with `utils.polish_select.validate`.

Fix, rebuild and re-score until every reviewer clears 4.5. Capture the score before the first
fix so you can show BEFORE and AFTER. The user sees the deck only after this.

### 5. Present, iterate, share

Show the user the deck path, the BEFORE/AFTER score table and anything still flagged. For
changes, edit the outline, rebuild, and run step 4 again on the changed slides.

To share it, propose the destination (a docs-store folder or a mail draft). Upload or send only
after the user says "send it".

### 6. Verify

Run these on the final `deck.txt`:

```bash
python3 utils/slop_linter.py deck.txt --density   # exit 2 = blocking residue
python3 utils/date_linter.py < deck.txt           # exit 2 = a weekday does not match its date
python3 utils/citation_gate.py <each cited URL>   # exit 1 = a broken link
```

Then check:

1. Every TODO item is done or N/A with a reason.
2. All three commands above exit 0.
3. Every slide has speaker notes, and every number on a slide has a source in the notes.
4. No slide has more than 6 bullets.
5. For an HTML deck: it opens offline and shows content with JavaScript turned off.
6. Nothing was uploaded or sent without "send it".

## Output
- The deck, for example `decks/<topic-slug>-YYYY-MM-DD.pptx` or `.html`, with its outline file
  and `deck.txt`
- The BEFORE/AFTER score table in chat
- A proposed upload or mail draft, sent only after "send it"

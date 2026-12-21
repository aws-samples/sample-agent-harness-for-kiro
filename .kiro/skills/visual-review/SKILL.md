---
name: visual-review
description: 'Visual and data-visualization review. Use when: ''visual review'', ''review the deck visuals'', ''is this slide too busy'', ''chart review'', or as the apelles stage in the Polish Loop. Scores visual hierarchy/data-ink/cognitive-load/composition/motion 1-5 for decks, web reports, PPTX, diagrams.'
metadata:
  agent: apelles
  pipeline: apelles
  aliases:
  - visual review
  - review the deck visuals
  - chart review
  - is this slide too busy
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Visual Review

Run by **apelles** (the painter who knew when a line was one too many).

## When to Use
- HTML decks, web reports, PPTX, diagram-heavy artifacts
- As the visual reviewer inside the Polish Loop (WEB-REPORT / DEEP templates)

## Scores (1-5 whole points)
| Dimension | 5 | 1 |
|-----------|---|---|
| Visual hierarchy | eye lands on the point first | flat, no focal path |
| Data-ink ratio | every mark carries meaning | chart junk |
| Cognitive load | one idea per slide, scannable | wall of text |
| Composition | aligned grid, balanced whitespace | cramped/misaligned |
| Motion restraint | purposeful, reduced-motion-safe | gratuitous or missing |

## Output
Score-contract JSON (`reviewer: apelles`, 5 dims, findings with concrete `fix` + `fingerprint`).
Reads artifact source (HTML/CSS/SVG); reads a rendered screenshot when provided to assess actual pixels.

## Rules
- Restraint scores high: don't demand animation for its own sake. Whole-point scores.
- Never invent/alter data. Fixer for visual findings: athena (structure) -> daedalus (build).

## Related
- `polish-loop` · `presentation-visuals` skill

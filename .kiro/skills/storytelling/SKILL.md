---
name: storytelling
description: 'Narrative craft review. Use when: ''storytelling'', ''narrative review'', ''does this story land'', ''review the arc'', or as the orpheus stage in the Polish Loop. Scores hook/arc/momentum/tension/resonance 1-5 for blogs, trip reports, weekly updates, keynotes, exec narratives.'
metadata:
  agent: orpheus
  pipeline: orpheus
  aliases:
  - storytelling
  - narrative review
  - review the arc
  - does this story land
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Storytelling: Narrative Craft Review

Run by **orpheus** (narrative critic, not the drafter/generator).

## When to Use
- Narrative artifacts: blog, trip report, weekly update, keynote, exec narrative
- As the narrative reviewer inside the Polish Loop (NARRATIVE / DEEP templates)
- NOT for utilitarian content (status update, checklist): orpheus will say narrative isn't the right tool

## Scores (1-5 whole points)
| Dimension | 5 | 1 |
|-----------|---|---|
| Hook | reason to keep reading in line 1 | generic preamble |
| Arc | clear problem->journey->payoff | shapeless fact list |
| Momentum | each para earns the next | drags/digresses |
| Tension | stakes set up and paid off | no stakes / no payoff |
| Resonance | a line the reader carries away | forgettable |

Uses the PSA arc (Problem -> Struggle -> Aha) and story archetypes where they fit.

## Output
Score-contract JSON (`reviewer: orpheus`, 5 dims, findings with concrete `fix` + `fingerprint`).

## Rules
- Never invent events/outcomes/stakes: reframe existing material only. Whole-point scores.
- orpheus judges the STORY; clio generates reports; calliope drafts. Distinct roles.

## Related
- `polish-loop` · `brain/knowledgebases/communication/` (PSA arc, tone)

## Structural rigor (pairs with narrative arc)
Narrative arc (hook/momentum/resonance) is THIS skill; slide-level **structural rigor** is its complement:
**action titles** (headline = takeaway, not topic), **Pyramid Principle** (conclusion first), **MECE**
support. See `knowledgebases/html-presentation-playbook.md` §Structural rigor + checklist C7. Read the
titles alone: they should be the storyline. (Pyramid Principle, Barbara Minto.)

---
name: copyedit
description: 'Independent line-editing pass. Use when: ''copyedit'', ''line edit'', ''tighten this'', ''edit this prose'', or as the aristarchus stage in the Polish Loop. Scores concision/clarity/rhythm/transitions/voice on 1-5 and returns concrete line edits. Distinct from drafting (calliope): aristarchus never wrote the draft.'
metadata:
  agent: aristarchus
  pipeline: aristarchus
  aliases:
  - copyedit
  - line edit
  - tighten this
  - edit this prose
  - sharpen the sentences
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Copyedit: Independent Line-Editing

The craft-of-the-sentence review, run by **aristarchus** (independent editor, never the drafter).

## When to Use
- As the prose-mechanics reviewer inside the Polish Loop (The Crucible)
- Standalone: "copyedit this", "tighten this", "line-edit this paragraph"
- NOT for facts (aletheia), strategy/senior (chiron), or exec-fit (themis): stay in the sentence lane

## What it scores (1-5 whole points)
| Dimension | 5 | 1 |
|-----------|---|---|
| Concision | every word earns its place | bloated, padded, redundant |
| Clarity | one unambiguous reading | tangled, vague antecedents |
| Rhythm | varied length, reads aloud well | monotone / choppy / run-on |
| Transitions | invisible logical seams | disjoint, non-sequitur |
| Voice fidelity | authentic author voice preserved | generic LLM mush |

**Voice fidelity is load-bearing**: the editor protects the author's voice, it does not
sand prose into corporate uniformity. Flag when a prior edit eroded voice.

## Anti-slop lens (aristarchus owns this: the "does this read as AI slop?" check)
In addition to the 5 prose dimensions, aristarchus applies the **anti-slop matrix**
(`brain/knowledgebases/quality/anti-slop-matrix.md`): the scored lens that answers a skeptical reader's
"this looks like AI slop." Emit these as additional dimensions in the same ScoreRecord:
- **S1 Specificity** · **S2 Point-of-view** · **S3 Filler/register** · **S4 Structure fit** ·
  **S5 Voice/cohesion** (+ **V1 Visual weight** for artifacts). Framework:
  `brain/knowledgebases/quality/anti-slop-framework.md`.
- **Discipline (from the evidence):** score CLUSTERS not singletons; weight structural/substance
  signals heavy and single surface tics light; apply the false-positive guards (never penalize
  perfect grammar, formal register, one em-dash, curly quotes, passive voice, markdown).
- **Defer, don't double-jeopardy:** facts/citations/tool-artifacts → aletheia (P0 hard fail);
  exec-fit/"so what" → themis. This lens OWNS banned-phrase match, structural uniformity,
  format-vs-task-fit, visual slop, and engram voice-drift.
- The strongest real tell is **elegant variation** (synonym-swapping a key noun); the human move is
  cohesion by repetition: reuse the key term.

## Output
Score-contract JSON (`reviewer: aristarchus`, 5 dimensions, findings with concrete `fix` +
`fingerprint`) + a short human summary. See the aristarchus agent prompt for the exact schema.

## Anti-patterns caught
Weasel words, LLM tells ("it's worth noting", "delve", adjective triads), hedging stacks,
buried leads, nominalizations, redundant pairs. Reference: `communication-standards/04_anti_patterns.md`.

## Rules
- Whole-point scores only. Concrete `fix` for every finding. Never introduce new facts.
- Preserve first-person voice, signature phrasings, intentional informality.

## Related
- `polish-loop`: the iterative review+fix loop aristarchus is a reviewer in
- `brain/knowledgebases/communication/`: the rules aristarchus enforces

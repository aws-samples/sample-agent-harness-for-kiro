---
date: 2026-09-16
type: reference
gated_by: citation-gate (14/15 sources live) + external+internal gather
pii: none
tags:
  - type/reference
  - scope/anti-slop
  - scope/crucible
  - scope/communication-standards
  - status/active
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Anti-slop framework: detecting and preventing AI slop in harness content

The reusable framework the harness agents use to avoid generating "AI slop" and instead produce sharp,
human-expert-grade content. Built from the Wikipedia page [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
(CC BY-SA 4.0, ideas only in our own words, no text copied), Simon Willison's
[use of the word "slop"](https://simonwillison.net/2024/May/8/slop/), and the harness's existing communication standards.

## What slop actually is (anchor before you score)

> **Slop = AI output shipped without human editorial judgment.** Simon Willison fixed the term
> (2024): slop is to AI what spam is to email. Unwanted, low-effort, uncurated. The defining feature is the **absence of a point of view, proportion,
> specificity, and verified provenance**: NOT any single surface tic.

**The one test behind every rule below:** *Does this show human editorial judgment. A point of
view, proportion (what matters most), specificity, and verified provenance?* Slop is the absence of
that judgment; sharp is its presence.

## Two working assumptions (these change how you score)

1. **Most "folk tells" are weak alone.** Human writers use em-dashes, lists of three and hedges too, so
   one of them says little about who wrote the text. We have not measured this ourselves and cite no study
   for it: it is a working assumption that is cheap to follow. **No single surface tic is a verdict.**
2. **Substance and cohesion matter more than surface tics.** A draft that names a thing and then keeps
   reaching for a synonym or pronoun reads as less specific than one that repeats the key noun. Treat
   this as a reviewer's heuristic, not a measured detector. **Cohesion-by-repetition reads as human;
   lexical over-diversity reads as slop.**

**Consequences for scoring (mandatory):**
- **Score clusters, never singletons.** Require co-occurrence before flagging prose. One em-dash is nothing.
- **Weight by measured strength.** Structural/substance signals are heavy; single surface tics are light.
- **Rigor/provenance is pass/fail, not weighted.** A fabricated citation or tool-artifact leak is a hard fail.
- **False-positive guards: do NOT penalize:** perfect grammar, formal register, an occasional em-dash,
  curly quotes, a single transition word, passive voice, or markdown (these are measured as *ineffective*
  or *backwards-pointing* indicators: flagging them is itself a slop-detector failure).

## The six failure classes (the taxonomy)

Slop decomposes into six detectable classes. Each: the signal → why it reads as slop → the sharp
alternative. the harness already forbids most of these in `brain/knowledgebases/communication/`; this unifies them.

### 1. Filler & weasel (texture)
- **Signal:** banned-phrase string matches + empty intensifiers. Banned: *delve, leverage (→use), utilize (→use), robust, seamless,
  comprehensive, cutting-edge, state-of-the-art, it's worth noting, in today's landscape, in the
  ever-evolving*. Empty intensifiers: *significantly, truly, incredibly, fundamentally, essentially*
  with no number. AI-vocab cluster: *tapestry, realm, landscape (figurative), pivotal, underscore,
  showcase, foster, testament*.
- **Why slop:** inflates gravitas without adding specificity; regresses to a generic authoritative register.
- **Sharp:** plain synonym or delete. "cut latency 40%" not "significantly improved performance."

### 2. Vagueness (no specificity)
- **Signal:** a quantifiable claim with no figure/date/named source. "many customers", "faster", "reduced costs".
- **Why slop:** reveals no real-world grounding. Pattern-matching, not reporting.
- **Sharp:** the specificity substitution: "deployed across 14 production accounts"; "45 minutes → 3
  minutes"; "$2,400 → $340/mo". Show, don't tell. Numbers build credibility.

### 3. Structural uniformity (no editorial shape)
- **Signal:** "Option 1:/Option 2:/Option 3:" systematic labeling; identical sub-bullets per item;
  every section heading→para→bullets→bold-takeaway; over-structuring a simple answer (headers on a
  two-sentence reply); listicle-ification (prose chopped into bullets); paragraph lengths within ~15%.
- **Why slop:** lists and templates substitute visual structure for reasoning; a wall of bullets has
  no through-line. Uniform rhythm reads machine-stamped.
- **Sharp:** vary depth by what matters; flow as prose when there's a logical thread; reserve lists for
  genuinely parallel discrete items. If sections are reorderable without loss, there is no argument.

### 4. False authority (rigor / provenance): PASS/FAIL
- **Signal:** fabricated experience ("most teams I've worked with"), invented prevalence ("comes up a
  lot"), vague attribution ("experts argue" / "AWS guidance says" with no title), fabricated/mis-
  resolving citations, confident wrongness on perishable facts, **tool-artifact leakage**
  (`oaicite`, `turn0search0`, `:contentReference`, `utm_source=chatgpt.com`), undated recency
  ("recently", placeholder `2025-XX-XX`).
- **Why slop:** confident + false is the most damaging slop; one failed citation erodes all trust.
  Tool-artifact leakage is 100%-confidence proof no human reviewed the output.
- **Sharp:** cite only sources you opened; verify every URL/DOI resolves; name the specific source +
  date; verify perishable facts live; strip all tool artifacts. **Defer to aletheia: hard veto.**

### 5. Voice erosion (generic mush)
- **Signal:** interchangeable corporate register; no stance; drift from the author's measured voice profile
  (for example average sentence length and contraction rate, measured on past writing); loss of first-person markers; "elegant variation"
  (refusing to repeat a key noun: the strongest lexical tell).
- **Why slop:** voice is what signals a human thought about it; its absence is the "empty calories" feeling.
- **Sharp:** write from a specific vantage; take a position that could be wrong; name the key term and
  reuse it (cohesion by repetition); ≥3 human markers in long-form ("in my experience", real failure story).

### 6. Reader-neglect & no point-of-view (substance)
- **Signal:** buried lede (answer not first); evenly-weighted everything (no signal of what matters
  most); correct-but-undifferentiated (comprehensiveness as a substitute for insight: covers all
  angles, commits to none); no falsifiable claim; generic examples ("imagine a company that..."); the
  "faces challenges / future outlook" boilerplate closer; defining the reader's own terms.
- **Why slop:** the defining substance failure. Smooths ideas into broadly-applicable statements
  rather than specific arguments; can't tell the load-bearing point from the footnote.
- **Sharp:** lead with the answer; make ONE strong falsifiable claim and defend it; spend words in
  proportion to stakes; one real dated named example beats three abstract ones; state the tradeoff and
  pick a side.

## Visual slop (for reports / decks / HTML): a seventh, artifact-only class
- **Signals:** decorative-not-informative visuals (looks polished, communicates nothing); the same
  generic AI aesthetic everywhere (identical banners/icons regardless of purpose); diagrams that
  restate the adjacent prose; identical-looking diagrams / one chart type for every data shape; color
  as decoration not encoding; generic emoji as formatting; "almost-right" typography (uneven kerning,
  stat glyphs inconsistent).
- **Sharp:** every visual carries information the text doesn't (topology, flow, tradeoff space,
  timing); match chart type to the data question; color encodes a variable or is neutral; no
  decorative emoji in professional artifacts; if removing a visual loses no meaning, cut it.

## Complementarity: do NOT duplicate existing gates
The anti-slop lens OWNS: banned-phrase string-match (class 1), structural-uniformity (class 3),
format-vs-task-fit (class 3), visual slop (class 7), and the voice-profile drift metric (class 5).
It DEFERS: facts/provenance → aletheia veto (class 4); exec-fit/buried-lede/"so what" → themis
(class 6 overlap); prose concision/rhythm → aristarchus. It EXTENDS
`communication-standards/04_anti_patterns.md` routing, not replaces it.

## Related
- Evaluation matrix and scoring: [[anti-slop-matrix]]
- Existing gates: [[04_anti_patterns]], [[08_tone_and_length_guide]], the copyedit skill (aristarchus)

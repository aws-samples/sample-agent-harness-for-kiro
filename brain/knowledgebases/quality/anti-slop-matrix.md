---
date: 2026-09-16
type: reference
pii: none
tags:
  - type/reference
  - scope/anti-slop
  - scope/crucible
  - status/active
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Anti-slop evaluation matrix: scoring rubric for harness agents

The scorable companion to `anti-slop-framework.md`. Agents self-apply this before shipping content;
the Crucible applies it as a review lens. Emits into the existing `utils/polish_score.py` ScoreRecord
contract (1-5, whole points), so no new plumbing. **Owned by aristarchus** (whose "Voice fidelity /
generic LLM mush" dimension is the anchor): respects the Crucible CAP-6-reviewers invariant.

## Scope: what this matrix scores vs defers (avoid double-jeopardy)
- **This matrix OWNS:** Filler/weasel (banned-phrase match), Structural uniformity, Format-vs-task-fit,
  Voice erosion (voice-profile drift), Visual slop. These are the SLOP dimensions below.
- **DEFERS to aletheia (hard veto):** fabricated/unverified facts, citations, tool-artifact leakage
  (framework class 4). Do not re-score facts: a False/fabricated verdict from aletheia is the floor.
- **DEFERS to themis:** exec-fit, buried-lede, "so what" (framework class 6 exec overlap).
- **DEFERS to aristarchus's own prose dims:** concision, rhythm (already scored). This matrix adds the
  *slop-specific* lens on top.

## The five scored SLOP dimensions (1-5, whole points)

Score each dimension. 5 = sharp/human-expert; 1 = textbook slop. **Score clusters, not singletons**
(one banned word ≠ a low score; a density of them does). **Apply the false-positive guards** (never
penalize perfect grammar, formal register, one em-dash, curly quotes, passive voice, markdown).

| Dim | Name | 5 (sharp) | 3 (mixed) | 1 (slop) | How to detect |
|-----|------|-----------|-----------|----------|---------------|
| **S1** | **Specificity** | Every claim carries a number, date, or named source; concrete real examples | Some claims specific, some vague | Vague throughout ("many", "faster", "significant") with no figures | Count quantifiable claims with NO figure/date/source; scan for the specificity-substitution failures |
| **S2** | **Point of view** | One strong falsifiable claim, defended; words spent in proportion to stakes; a side is taken | Has a thesis but hedges it / evenly-weighted in places | Correct-but-undifferentiated; covers all angles, commits to none; no rankable "what matters most" | Ask: could I reorder the sections without loss? Is there a claim that could be *wrong*? |
| **S3** | **Filler & register** | Plain precise words; no banned phrases; confident specific sentences | A few LLM-vocab words / mild hedging | Banned-phrase cluster (delve/leverage/robust/seamless…), hedge pile-up, empty intensifiers, "certainly!" leakage | String-match the banned list; count hedges/para (>3 = flag): as a CLUSTER |
| **S4** | **Structure fit** | Shape varies by content; prose where there's a thread; lists only for parallel items; format matches the task | Some over-structuring / uniform sections | "Option 1/2/3" labeling; every section identical rhythm; listicle-ification; headers on a 2-sentence answer | Are all sections the same template? Is a simple answer over-structured? Bullets where prose belongs? |
| **S5** | **Voice & cohesion** | Authentic vantage; repeats key nouns (cohesion); ≥3 human markers in long-form; consistent with the author's voice profile | Some generic stretches | Generic corporate mush; elegant variation (synonym-swapping key terms); no stance; voice-profile drift | Does adjacent-sentence vocabulary overlap (human) or synonym-swap (slop)? Any first-person stance? |

**Plus a PASS/FAIL provenance gate (not scored 1-5):**
- **P0 Provenance/rigor:** any fabricated citation, unresolving URL/DOI, or **tool-artifact leak**
  (`oaicite`, `turn0search0`, `:contentReference`, `utm_source=chatgpt.com`, placeholder `2025-XX-XX`)
  = **HARD FAIL** regardless of S1–S5. Routes to aletheia.

**Plus a visual dimension (artifacts only: reports/decks/HTML):**
- **V1 Visual weight (1-5):** 5 = every visual adds information the text can't carry, chart type
  matches the data question, color encodes a variable, no decorative emoji; 1 = decorative-only
  visuals, diagrams restating text, identical charts, generic emoji, color-as-decoration.

## Aggregate slop score + gate
- **Slop score = weighted mean of S1–S5** (+ V1 for artifacts), on the 1-5 scale.
- **Weights (by measured strength + editorial importance):** S2 point-of-view ×1.5, S1 specificity
  ×1.3, S5 voice/cohesion ×1.2, S4 structure ×1.0, S3 filler ×0.8 (surface tics are the lightest),
  V1 ×1.0 for artifacts.
- **Gate (aligns with the Crucible tiered threshold, NOT themis's standalone 3.5):**
  routine ≥ 4.0 / high-stakes (customer, public, leadership) ≥ 4.5.
- **Dual-gate rule (inherited from the Crucible):** `min(dimension) ≥ threshold − 0.25` AND
  `weighted_mean ≥ threshold`. A single slop dimension can't be masked by a high average.
- **P0 is a floor:** any P0 hard-fail blocks convergence regardless of the aggregate.

## 8-point self-check (agents run this BEFORE emitting; cheap, no scoring)
1. Did I **lead with the answer**, or bury it?
2. Is there **one claim here that could be wrong**: a real point of view? (If not → slop class 6.)
3. Can I replace a vague phrase with a **number, date, or named source**? (Do it.)
4. Any **banned phrases**? (delve, leverage, robust, seamless, comprehensive, "it's worth noting",
   "in today's landscape", cutting-edge, triple-adjective chains.) → cut/replace.
5. Are my **sections all the same shape**, or does shape follow content? Am I over-structuring a
   simple answer?
6. Did I **repeat key nouns** (good cohesion) or synonym-swap them (elegant-variation slop)?
7. Every **visual**: does it add information the text can't, or is it decoration? (Cut decoration.)
8. Every **citation opened and every URL/date verified**? Any **tool-artifact** left in? → P0 hard fail.

## Wiring
- **Crucible / Polish Loop [WIRED]:** `.kiro/skills/polish-loop/SKILL.md` invariant **I8** routes any
  prose/report/deck review to this matrix; aristarchus emits an additional `slop` dimension-set
  (S1–S5 + V1) in its existing ScoreRecord, picked up by the dual gate + learning loop. Each finding
  carries a `fingerprint` (e.g. `slop-banned-phrase-delve`) so a pattern recurring across ≥3 artifacts
  becomes SYSTEMIC via the analyzer → the promote step → `learned/global.md`.
- **aristarchus (owner) [WIRED]:** loads `anti-slop-framework.md` + `anti-slop-matrix.md` as agent
  resources AND carries the anti-slop lens + discipline in its prompt (`.kiro/agents/aristarchus.json`),
  plus the `.kiro/skills/copyedit/SKILL.md` section. So the rubric travels with the agent, not just the skill.
- **calliope @review (draft-time) [WIRED]:** the 8-point self-check + S1–S5 is in calliope's @review mode
  and Quality Gate (`.kiro/agents/calliope.json`), catching slop pre-loop.
- **Agent design standards [WIRED]:** the Communication Pipeline in `agent-design-standards.md` names the
  aristarchus anti-slop lens.
- **Weekly human-review gate [EXISTING]:** already asks "are proposals making the writing more generic?": this
  matrix operationalizes that question.
- **Steering Executive Quality Gate [REFERENCED]:** the Crucible (PL) is the high-bar path in the steering
  Exec Quality Gate; this matrix is the anti-slop dimension the PL applies.

## Related
- [[anti-slop-framework]]: the taxonomy, evidence and sharp alternatives
- The copyedit skill (aristarchus, owner) and the polish-loop skill (the Crucible)

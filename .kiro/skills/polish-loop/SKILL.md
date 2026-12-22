---
name: polish-loop
description: 'Iterative, dynamically-composed, scored review+fix loop. Use when: ''PL'', ''polish loop'', ''polish this'', ''review loop'', ''refine this'', ''refinement loop'', ''sharpen until it''s ready'', ''run the crucible''. zeus selects the right reviewer council for the artifact, runs a scored deep-dive review, a fixer implements the recommendations, the SAME reviewers re-score, and it iterates until every member AND the overall clear the threshold (tiered 4.0/4.5, overridable). Systemic findings feed the brain learning loop.'
metadata:
  agent: zeus
  pipeline: zeus (selector) -> reviewers (parallel) -> fixer -> re-score (loop)
  team_name: The Crucible
  aliases:
  - PL
  - polish loop
  - polish this
  - review loop
  - refine this
  - refinement loop
  - run the crucible
  - sharpen until ready
  - polish this doc
  - PL on
  - polish the doc
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# PL: The Crucible (Polish Loop)

An iterative review-and-fix loop that refines a work product until it clears a quality bar.
The communication gate, the three-lens re-check and the technical review **review once**; the
creative pipeline **creates**; the harness engineering review **reviews changes to the harness**.
**The polish loop reviews, FIXES, and iterates** until the work clears the bar. It sits next to
those workflows; it does not replace them.

Prior art (ideas only, our own wording): Anthropic's
[evaluator-optimizer pattern](https://www.anthropic.com/research/building-effective-agents),
[Self-Refine](https://arxiv.org/abs/2303.17651) (Madaan et al.) and
[LLM-as-a-judge](https://arxiv.org/abs/2306.05685) (Zheng et al.).

## When to Use
- Any work product you want iteratively refined to a quality bar: email, chat post, blog,
  trip report, weekly update, presentation, web report, code/IaC.
- Manual: "PL", "polish this", "run the crucible", "refine this until it's ready".
- The loop is PRE-SEND and internal; the final artifact still passes the outbound-safety hook.

## How zeus runs it

### Step 1: Selection (zeus decides)
zeus reads the ask (artifact + context) and CONVENES the reviewer council. Use the templates +
invariants as guidance, then state the chosen set and rationale in the run header. zeus MAY add,
drop, or substitute reviewers when the artifact warrants, but must say why.

Guidance (from `utils/polish_select.py`):

| Template | Trigger | Reviewers | Fixer | Threshold |
|----------|---------|-----------|-------|-----------|
| NIMBLE | quick important internal msg | aletheia + aristarchus | calliope | 4.0 |
| STANDARD | default comms, external/leadership touch | aletheia + aristarchus + chiron + themis | calliope | 4.0 |
| CUSTOMER-EXTERNAL | leaves the building to a customer | + hermes + pistis | calliope | 4.5 |
| NARRATIVE | blog / trip report / weekly update / keynote | aletheia + orpheus + aristarchus + sappho + chiron | calliope (clio for reports) | 4.5 |
| DEEP / FINAL-POLISH | final deck / board doc | aletheia + chiron + themis + socrates + orpheus + sappho | calliope / athena | 4.5 |
| WEB-REPORT / VISUAL | web report / HTML / PPTX | aletheia + athena + apelles + pistis + sappho + themis | athena -> daedalus | 4.5 |
| CODE | source / IaC | aletheia + prometheus + socrates | prometheus | 4.0 |

**Selection rules (`polish_select.fallback` applies them; override only with a stated reason):**
- **aletheia always sits on the council** (fact-check, with a veto). It is never dropped.
- Structure or system design (web, deck, design, code) -> add athena. Deck, web or other visual -> add apelles (daedalus can be the fixer).
- High stakes -> add socrates. Narrative (blog, report, trip report, weekly) -> add orpheus. Customer, public or visual -> add pistis.
- Any prose -> add aristarchus (an independent editor, so the drafter never reviews its own text).
- **Customer-facing or read-aloud prose (deck notes, blog, email, web report) -> +sappho (humanizer)**: detects AI tells (not-X-but-Y, staged closers, deep-sounding sayings, stock AI words, bold-as-decoration) and rewrites to human voice WITHOUT changing facts. Distinct from aristarchus (mechanics) and orpheus (arc): sappho owns the "does a human sound like this" axis. Skill: the humanizer skill, installed from upstream (`.kiro/skills/humanizer/README.md`). Keeps deliberate technical contrasts; scores clusters not singletons.
- **Any prose, report or deck -> aristarchus applies the ANTI-SLOP matrix** (`brain/knowledgebases/quality/anti-slop-matrix.md`:
  S1 specificity · S2 point-of-view · S3 filler · S4 structure-fit · S5 voice/cohesion · V1 visual-weight).
  Score clusters not singletons; apply false-positive guards; P0 (fabricated cite / tool-artifact leak)
  is a hard fail routed to aletheia. Gates at the same tiered threshold (4.0/4.5).
- CAP 7 reviewers (raised from 6 when the humanizer lens is added on a high-stakes customer/deck artifact).

After deciding, VALIDATE with `python3 -c "from utils.polish_select import validate; ..."` (aletheia
present, at most 7 reviewers, no duplicates) and AUDIT zeus-vs-baseline drift (`polish_select.audit`) for the learning log.

### Step 2: Run the loop
Drive `utils/polish_loop.run_polish_loop(content, reviewers, review_fn, fix_fn, cfg)`:
- `review_fn(artifact, reviewer)` = `use_subagent(agent_name=reviewer, query="...emit score-contract JSON...")`.
- `fix_fn(artifact, findings, protect_dims)` = `use_subagent(agent_name=fixer, query="apply these fixes, preserve protected dimensions, do not add facts...")`.
- `cfg = LoopConfig(threshold=<tiered>, max_iter=4, content_type=..., voice_guard=True for prose)`.

Each round: parallel review -> normalize to 1-5 -> **dual gate** (`min >= T-0.25` AND `weighted_avg >= T`)
+ **aletheia veto** -> converged? Guards fire automatically (regression rollback, voice-drift rollback,
plateau stop, ping-pong CONTESTED escalation, scoring-drift retain). Every round appends to
`tmp/polish/{run_id}.md`.

### Step 3: Convergence contract
- **Converged** = every member >= threshold (with hysteresis on the min) AND weighted avg >= threshold
  AND aletheia not vetoing. Default threshold tiered 4.0 (routine) / 4.5 (high-stakes); override with
  `--threshold` / `--override`. User asked for **>4.5 unless stated otherwise**: honored as the
  high-stakes bar + explicit override.
- **aletheia re-verifies the FULL fixer output every round**; any newly-introduced/altered claim resets
  to UNVERIFIED and must be re-verified before convergence (closes the self-manufactured-error gap).
- **Fixer never scores its own dimension.**
- **`--accept-current`**: at any round boundary the user may accept the current best and exit.
- **Non-convergence** (max_iter / plateau / no fixable findings): return the BEST-scoring artifact +
  full history + unmet objections and ESCALATE to the human. NEVER silently ship.

### Step 4: Present
Show the scorecard (per-reviewer 1-5 + overall min/avg), rounds taken, the final artifact, and any
CONTESTED (rubric-conflict) items needing a human call. Then the normal send gate applies.

> **Below the Crucible sits the deterministic L0 layer.** The Crucible is the *scored* (L1) review.
> When the polished artifact is drafted or sent (email/chat), the enabled hooks see the exact call:
> `hooks/date_check.py` blocks a confirmed weekday/date mismatch and `hooks/outbound_gate.py`
> holds every send for approval. Before you send, run the two linters by hand (no hook calls
> them): `python3 utils/date_linter.py <file>` (more date formats, exit 2 on a confirmed mismatch)
> and `python3 utils/slop_linter.py <file> --density` (exit 2 on machine residue, WARN on
> placeholders). These never score: see
> `brain/knowledgebases/harness/agent-design-standards.md` → Communication Quality Authority Map. A draft can clear
> the Crucible on prose quality and still fail on a wrong weekday or leftover residue;
> both layers are intentional and non-redundant.

## Learning loop (see P2)
Every round logs to `logs/polish-loop/{run_id}.jsonl`. Weekly, cassandra mines fingerprints: a
finding recurring across >=3 distinct artifacts -> SYSTEMIC -> `.kiro/retro/pending/*.json` ->
`retro_promote` -> `learning/learned/global.md`, surfaced in the WR human-review gate (which
also checks "are proposals making the writing more generic?"). Nothing auto-edits steering.

## Overrides / escape hatches
- Name a template: `PL DEEP: <content>` · `+agent` / `-agent` · `--threshold 4.5` · `--max-iter 6` · `--override`
- `PL quick:` = NIMBLE.

## Related
- three-lens re-check (`triumvirate`), communication gate (`communication-gate`), technical review (`review-conclave`): single-pass reviews
- creative pipeline (`creative-forge`): builds content · harness engineering review (`retro-engineering-review`): reviews harness changes
- `copyedit`: aristarchus line-edit skill
- `utils/polish_loop.py`, `utils/polish_select.py`, `utils/polish_score.py` (round logging: pass `LoopConfig.on_round`)

## Document Mode (artifact track: .docx)

When the artifact is a **document shipped as a binary file** (a generated `.docx`, not
loose prose), run the Crucible in **document mode** via `utils/polish_doc.py`. Triggers:
"PL on <file.docx>", "polish this doc", "polish the account plan". Same loop philosophy,
plus three document-specific concerns the prose loop does not cover:

1. **Written-up rubric (not in-head).** Scores against `config/polish-loop-doc-rubric.yaml`:
   7 dims (Conciseness, Factual[veto], Humanness, Clarity, Weasel, Exec-fit, Actionability),
   ONE canonical divisor (10.0). Loader: `polish_score.load_doc_rubric`; scorer:
   `score_document`. This kills score drift (one session floated 4.74/4.82/4.70 from one
   rubric: now structurally impossible).
2. **Persisted measurement.** `run_doc_polish` writes `NN-measurement.md` beside the working
   markdown on first score and appends BEFORE/AFTER + delta each iteration. Never reconstruct
   a score from memory (steering Review-Loop Scoring Rule).
3. **Byte-cleanliness is a HARD convergence precondition.** `utils/verify_docx.py` must exit 0
   (no backticks, stray markdown, marker leak, orphaned @mention roster, wrong core-props
   author, machine residue) BEFORE the loop may declare the doc READY. Quality score AND gate,
   both required. Fail-closed: a gate error = BLOCK, never READY.

**The document loop:**
```
evaluate (rubric score + verify_docx gate)
  -> persist NN-measurement.md (BEFORE captured once)
  -> fix (fixer edits the MARKDOWN source)
  -> regen (generator adapter: markdown -> docx)
  -> re-gate (verify_docx on the REGENERATED file)
  -> re-score (same rubric)
  -> READY only when overall>=threshold AND every section>=threshold AND gate ok
```

**Honest boundary:** the gate verifies BYTES, not LAYOUT. "READY" = byte-clean + quality bar;
a **human still owns the visual + page-count pass** (there is no local renderer). The result
`note` states this. The 7-dim rubric is OUR editorial scoring, not an independent tool: label
it so; only the verify_docx gate is deterministic.

**Generators are injected** so document mode is not project-specific:
`polish_doc.register_generator(name, adapter)` where `adapter(markdown_path, out_docx_path) -> out`.
For a script-based generator use `polish_doc.subprocess_generator(script_path)`.

**Driver:** `polish_doc.run_doc_polish(markdown_path, docx_path, score_fn=..., fix_fn=..., cfg=DocLoopConfig(...))`
where `score_fn`/`fix_fn` wrap the reviewer/fixer sub-agents (as in prose mode). `DocLoopConfig`
carries `threshold`, `generator`, and the gate params (`forbid` opt-in, `authors`, `creator`).

Engine: `utils/polish_doc.py` · rubric: `config/polish-loop-doc-rubric.yaml` · gate:
`utils/verify_docx.py` (all three optional, not shipped).

### Before the reveal

A crafted artifact (deck, document, report, outbound email, web page) clears this loop before the person first sees it. Record each round's score in `<artifact>.polish.json` (`rounds[]` with `artifact_sha256` and per-reviewer dimension scores), keep round 1 as the BEFORE score, and run `python3 utils/reveal_check.py <artifact>` before calling it ready. Exit 1 with UNSCORED means the text changed after the last scored round. Show the `dimension | before | after | note` table with both averages and any panel spread of 2 or more.

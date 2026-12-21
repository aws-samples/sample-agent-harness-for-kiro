---
agents:
  primary: zeus
  pipeline: hermes + daedalus(investigate) → athena(design) → socrates + daedalus + hestia + aletheia(engineer-review) → themis(gate) → zeus(align+apply)
date: 2026-08-31
type: workflow
acronym: RE-ENG
aliases:
- retro
- retro review
- run retro
- retro engineering review
- engineering conclave
- review retro candidates
- engineer the retro
tags:
- type/workflow
- scope/retro
- scope/engineering
- status/active
pii: none
tier: quality
needs: []
description: Engineering review of learned-rule candidates before they enter the running system.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# RE-ENG: Retro Engineering Review (the harness engineering review)

> Not shipped in this pack: `utils/sync_kiro.py`. It is optional tooling you bring yourself; docs/DEPENDENCIES.md says what it does and which parts are public. Until you add it, follow the steps by hand.

Deep engineering review of retro candidates before they are promoted into the running
system. Where the comms three-lens re-check (aletheia → chiron → themis) and communication gate
(hermes → aletheia → chiron → themis) judge *content*, **The harness engineering review** judges *engineering
changes*: does each candidate belong, where does it live, will it wire in and fire, what
does it collide with, and is the whole change set operationally sound and reversible.

The harness engineering review exists because retro changes routinely touch **hooks, agent wiring, config
sync, and launched-process behavior**: exactly the surface the comms pipelines don't cover.

## Trigger
"RE-ENG", "retro engineering review", "engineering conclave",
"review the retro candidates", "engineer the retro". Also invoked automatically at the end of a
retro review when candidates need engineering assessment before growth.

## The harness engineering review: Members

| Role | Agent | Mandate |
|------|-------|---------|
| Architect | **athena** | Design each accepted change: correct artifact, minimal diff, no anti-patterns, consistent with design-standards |
| Integrator | **daedalus** | Wiring + collision: which artifact, will it fire, what does it conflict with, rollback |
| Systems Administrator | **hestia** | Operational: hooks (agent + git), golden-source sync, daemons/MCP host, ordering/interaction |
| Developer | **prometheus** | (on demand) code-level review when a candidate implies a code/script change |
| DevOps | **atlas** | (on demand) when a candidate touches AWS infra / IaC |
| Skeptic | **socrates** | Premortem: what breaks, collisions, regressions, hook false-positive risk |
| Fact/Consistency | **aletheia** | Does the change contradict an existing rule? Are its evidence/counts accurate? |
| Gate | **themis** | Engineering-readiness: clear, minimal, correctly targeted, reversible |

Orchestrated by **zeus** (who does NOT do the review work: delegates and assembles).

## Inputs
- Pending retro candidates: `.kiro/retro/pending/*.json` (each has instincts with trigger/do/dont/confidence/severity/reinforces)
- Existing instincts: `learning/learned/global.md`
- Evolution proposals: `knowledgebases/evolution-proposals.md`
- Steering rules: `.kiro/steering/*.md`
- Prompts: `prompts/*.md`
- Agents: `.kiro/agents/*.json`
- Hooks: `scripts/*hook*` + `.git/hooks/`

## Pipeline (7 steps)

### Step 0: Scope + Load (engine, not ad hoc)
Build the ledger with the retro review engine. It loads every pending candidate (and any
archive dir you pass), normalizes the analyzer formats, dedups twins, clusters, and matches
each cluster against the WHOLE existing system: curated and auto instincts, skill-rules,
steering golden source, the tooling guide, and hook scripts.
```
python3 utils/retro_review.py build [--include .kiro/retro/archive/<dir>]
python3 utils/retro_review.py batches .kiro/retro/review/<date>-ledger.json --size 41
```
Output: `.kiro/retro/review/<date>-ledger.{json,md}` and reviewer batch files. Each
cluster carries a deterministic PRE-verdict (ENFORCED/COVERED/REFINE/GEM/GAP/NOISE) and its
top-5 existing matches. The PRE-verdict is triage only. Similarity is coarse (first run:
37.8% reviewer agreement), so Step 1 is mandatory for EVERY cluster.

### Step 1: INVESTIGATE: reasoned verdict for EVERY cluster (parallel reviewers)
Fan out one reviewer per batch (parallel subagent stages, no depends_on). Each reviewer
follows `config/retro-review-rubric.md` and verifies coverage by reading or grepping the cited
files. It writes one JSONL line per cluster: `{id, verdict, reasoning, recommendation,
target, confidence}`. Then merge:
```
cat .kiro/retro/review/<date>-verdicts-b*.jsonl > .kiro/retro/review/<date>-verdicts.jsonl
python3 utils/retro_review.py merge .kiro/retro/review/<date>-ledger.json .kiro/retro/review/<date>-verdicts.jsonl
```
`merge` reports final verdict counts, `unreviewed` (must be 0), and `pre_agreement`. Track
`pre_agreement` run over run as the engine's calibration signal.

Also audit the EXISTING store in this step. List the Auto-Learned rules with no Do line,
generic tool-correction counters ("When using shell"), and curated rules in the wrong section.
Each gets KEEP / GRADUATE / MERGE / PRUNE, so the store shrinks as well as grows.

daedalus (@wire) runs alongside on GEM + SPLIT clusters only: target artifact + wiring
mechanism, and whether a hook beats prose.

### Step 2: DESIGN (athena)
Input: the merged ledger. COVERED/ENFORCED/NOISE are closed and need no design. athena works
only on REFINE + GEM + SPLIT (+ GAP marked for a skill-rules home), grouped by target heading:
one consolidated edit per heading, never one sentence per cluster. Prefer folding into an
existing rule. Every new rule must state its section and why a hook would not do the job.
```
use_subagent(agent_name="athena", query="review: Design the minimal, correctly-targeted change for each accepted retro candidate below. For each: target file, exact text to add/edit, and why it belongs there vs elsewhere. \n\nACCEPTED CANDIDATES + daedalus surface map:\n{accepted}")
```

### Step 3: ENGINEER-REVIEW (parallel: socrates + daedalus + hestia + aletheia)
Run all four simultaneously against athena's designed changes:

- **socrates (premortem):** what breaks: collisions, ordering, regressions, hook false-positive risk
- **daedalus (collide):** collision-scan + rollback-plan against the EXISTING system
- **hestia (@hearth):** operational review: hook type (agent vs git), drift, firing surface, golden-source discipline, MCP host/daemon impact
- **aletheia:** consistency: does any designed change contradict an existing rule; are the candidate's cited counts/evidence accurate

```
use_subagent(agent_name="socrates", query="premortem: These designed changes will be applied to the running the harness system. What breaks? Collisions with existing hooks/rules, ordering, regressions, hook false-positives.\n\n{designed_changes}")
use_subagent(agent_name="daedalus", query="collide: {designed_changes}")
use_subagent(agent_name="hestia", query="@hearth: {designed_changes}")
use_subagent(agent_name="aletheia", query="Verify each designed change does not contradict an existing rule, and that the candidate's cited evidence/counts are accurate.\n\n{designed_changes}")
```

### Step 4: GATE (themis)
Engineering-readiness gate on the full change set.
```
use_subagent(agent_name="themis", query="gate: Engineering change set for retro growth. Judge: clear, minimal, correctly targeted, reversible. \n\n{designed_changes + review_findings}")
```
PASS (avg ≥ 3.5) → proceed. FAIL → return to Step 2 with findings.

### Step 5: ALIGN
Zeus assembles the outputs into a single decision artifact:
- **Per-candidate verdict table**: ACCEPT / REFINE / REJECT (with reason), target artifact, wiring, collision, rollback
- **Implementation plan**: ordered list of exact edits per artifact
- **Collision report**: any BLOCKING collisions that must be resolved first
- **Wiring proof**: the verifier tool output showing the pre-apply state is clean

### Step 6: APPROVAL GATE (MANDATORY)
Present the alignment artifact to the user. **Nothing is written until explicit go-ahead.**
User may approve all, approve a subset by number, refine, or reject.

### Step 7: APPLY + RE-VERIFY
On approval, for each accepted change:
- **Instincts** → append to `learning/learned/global.md`; promote/decay pending via
  `python3 -c "from utils import retro_promote; retro_promote.process_pending()"` (or targeted write)
- **Instinct consolidation / data-driven sizing** → review proposals from
  `python3 -c "import sys; sys.path.insert(0,'utils'); import retro_promote as r, json; print(json.dumps(r.consolidate(dry_run=True)['proposals'], indent=2, default=str))"`.
  This returns dedup clusters + facet-gated merge-by-append proposals + the data-driven
  retention target: PROPOSAL-ONLY. Approve per-item (H11: not batch on the first run);
  the schema writer preserves curated rules and Do/Don't lines (validate them with an
  independent panel). Never auto-apply.
- **Steering rule / prompt** → edit golden source in `config/`, then `python3 utils/sync_kiro.py --push`
- **Agent JSON** → edit + `python3 utils/sync_agent_context.py` + `python3 utils/generate_ecosystem.py`
- **Hook** → edit golden source in `scripts/`, install to `.git/hooks/` if a git hook, wire into agent `hooks{}` if an agent hook
Then **re-run the verifier ladder to prove the applied state is clean**:
```
python3 utils/wiring_verifier.py
python3 utils/hook_drift_check.py
python3 utils/audit_hooks_mcp.py
```
Close processed pending files (do NOT delete). Files whose every candidate is
COVERED/ENFORCED/NOISE move to `.kiro/retro/archive/reviewed-<date>/`. The rest stay until
their approved edits are applied:
```
python3 utils/retro_review.py close .kiro/retro/review/<date>-ledger.json --apply
```
Selective commit (only the touched files) with message `chore(retro): promote N candidates via RE-ENG`.
Present a VG-style completion table (built → wired → verified → committed).

## Skip Conditions
| Condition | Action |
|-----------|--------|
| Candidate is a pure DUPLICATE (hermes) | Skip design; record as reinforcement (confidence bump) only |
| No candidate touches code/scripts | Skip prometheus |
| No candidate touches AWS infra | Skip atlas |
| Candidate touches ONLY an instinct file (no hook/rule/agent) | hestia review is light (schema + dedup only) |

## Related
- three-lens re-check (`triumvirate`): comms judgment (aletheia → chiron → themis)
- communication gate (`communication-gate`): comms review (hermes → aletheia → chiron → themis)
- LN (`learn`): shallow instinct extraction (feeds candidates INTO the harness engineering review)
- `utils/retro_review.py` (Step 0/1/7 engine), `config/retro-review-rubric.md` (reviewer rubric)
- `utils/retro_promote.py` (auto-drain; holds new rules once CAP is reached), `utils/wiring_verifier.py`, `utils/audit_hooks_mcp.py`, `utils/hook_drift_check.py`

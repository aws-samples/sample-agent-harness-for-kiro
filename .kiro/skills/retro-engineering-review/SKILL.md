---
name: retro-engineering-review
description: 'Deep engineering review of retro candidates before growth into the running system. Use when: ''retro'', ''retro review'', ''run retro'', ''RE-ENG'', ''retro engineering review'', ''engineering conclave'', ''review the retro candidates'', ''engineer the retro''. Investigates each candidate (new vs duplicate), designs the change, reviews wiring/hooks/collisions/operational-soundness, gates it, and produces an aligned implementation plan. The engineering counterpart to the communication reviews.'
metadata:
  agent: zeus
  pipeline: hermes + daedalus → athena → socrates + daedalus + hestia + aletheia → themis → zeus
  aliases:
  - RE-ENG
  - retro engineering review
  - engineering conclave
  - review the retro candidates
  - engineer the retro
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# The harness engineering review: Retro Engineering Review (RE-ENG)

Engineering-grade review pipeline for retro candidates. The comms three-lens re-check and
communication gate judge *content*; **The harness engineering review** judges *engineering changes*: the exact
surface retro changes touch: instincts, steering rules, prompts, agents, and **hooks**.

Full procedure: `workflows/retro-engineering-review.md`.

## When to Use
- Reviewing pending retro/instinct candidates in `.kiro/retro/pending/*.json` before promoting them
- Any change set that touches hooks, agent wiring, prompts, steering rules, or config sync
- After `LN`/`learn` extracts candidates and they need an engineering (not just content) review
- Manual trigger: "retro", "retro review", "RE-ENG", "engineer the retro"

## The harness engineering review: Members

| Role | Agent | Mandate |
|------|-------|---------|
| Architect | **athena** | Design each change: correct artifact, minimal diff, no anti-patterns |
| Integrator | **daedalus** | Wiring + collision: will it fire, what breaks, rollback |
| Systems Administrator | **hestia** | Hooks (agent + git), golden-source sync, daemons/MCP host, ordering |
| Developer | **prometheus** | (on demand) code/script-level review |
| DevOps | **atlas** | (on demand) AWS infra / IaC changes |
| Skeptic | **socrates** | Premortem: regressions, collisions, hook false-positives |
| Fact/Consistency | **aletheia** | Contradicts an existing rule? Cited counts accurate? |
| Gate | **themis** | Engineering-readiness: clear, minimal, targeted, reversible |

Orchestrated by **zeus** (delegates + assembles; does not do the review itself).

## Pipeline

```
0. Scope + Load: utils/retro_review.py build + batches (cluster, match vs whole system, PRE-verdict)
1. INVESTIGATE (∥): 1 reviewer per batch (config/retro-review-rubric.md): verdict+reasoning for EVERY cluster
                        (ENFORCED/COVERED/REFINE/GEM/GAP/NOISE/SPLIT) -> retro_review.py merge; + store audit; daedalus @wire on GEMs
2. DESIGN: athena: one consolidated edit per target heading (REFINE+GEM+SPLIT only)
3. ENGINEER-REVIEW(∥): socrates premortem + daedalus collide + hestia @hearth + aletheia consistency
4. GATE: themis engineering-readiness (avg ≥ 3.5)
5. ALIGN: zeus: verdict table + implementation plan + collision report + wiring proof
6. APPROVAL GATE: present to user; NOTHING written until explicit go-ahead
7. APPLY + RE-VERIFY: apply, re-run wiring_verifier + hook_drift_check + audit_hooks_mcp, retro_review.py close --apply, commit
```

## Output Format

```
## The harness engineering review: Retro Engineering Review

### Candidates: N (M new, K duplicate, J partial)

### Verdict Table
| # | Candidate | New? | Target Artifact | Fires? | Collision | Gate | Verdict |

### Implementation Plan
1. {artifact}: {exact edit}. Rollback: {undo}

### Collision Report
{BLOCKING items, or "none"}

### Wiring Proof
{wiring_verifier / hook_drift_check output}

### Decision: APPLY N / HOLD
```

## Skip Conditions
| Condition | Action |
|-----------|--------|
| Pure DUPLICATE (hermes) | Skip design; reinforcement (confidence bump) only |
| No code/script change | Skip prometheus |
| No AWS infra change | Skip atlas |
| Instinct-file-only change | hestia review light (schema + dedup) |

## Related
- three-lens re-check (`triumvirate`): comms judgment
- communication gate (`communication-gate`): comms review
- LN (`learn`): shallow instinct extraction that feeds candidates into the harness engineering review
- `workflows/retro-engineering-review.md`: full procedure

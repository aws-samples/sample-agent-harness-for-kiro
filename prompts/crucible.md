---
date: 2026-08-03
type: kiro-prompt
acronym: crucible
tags:
  - type/kiro-prompt
  - scope/global
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# The Crucible (aka The Tribunal)

**Aliases**: crucible, tribunal, experiment review, panel review, stress test protocol

**Trigger**: `@crucible` or `@tribunal` or say any alias above.

Multi-agent review panel for experiment protocols, benchmark designs, and empirical claims. Subjects the protocol to critique from 4 specialist perspectives before approval.

```
Run The Crucible review panel on the given experiment protocol or empirical claim.

## PANEL COMPOSITION

| Seat | Agent | Lens | Key Question |
|------|-------|------|--------------|
| Presenter | galileo | Methodology | "Here's what I designed and why." |
| Chair 1 | socrates | Logical validity | "Are your assumptions sound? What are you NOT seeing?" |
| Chair 2 | ptolemy | Measurement validity | "Can your data support your claims? N=? Effect size?" |
| Chair 3 | themis | Executive relevance | "If H1 is confirmed, does anyone care? Is this worth the cost?" |
| Chair 4 | hestia | Operational validity | "Would this work in the field? Can others reproduce it?" |

## PROCEDURE

### Step 1: Presentation (galileo)
Galileo summarizes the protocol in <200 words:
- Research question
- Design (what's compared, what's controlled)
- Key metrics
- Budget and timeline

### Step 2: Critique (all 4 chairs, in parallel)
Each chair produces their assessment using their specific framework.
No chair sees another's critique before writing their own (independent).

### Step 3: Synthesis
Collect all 4 critiques. Identify:
- CONSENSUS issues (raised by 2+ chairs) → MUST address
- SINGLE-CHAIR issues → SHOULD address or acknowledge
- CONTRADICTIONS between chairs → Present both, user decides

### Step 4: Verdict

| Verdict | Meaning | Action |
|---------|---------|--------|
| 🟢 PROCEED | Protocol is sound, execute as-is | Move to execution |
| 🟡 REVISE | Specific issues identified, fixable | Galileo revises, re-present if major |
| 🟠 REFRAME | Wrong question or wrong method | Redesign the experiment |
| 🔴 ABANDON | Not worth the resources or fundamentally flawed | Kill it, document why |

Verdict requires ≥3 of 4 chairs agreeing. Split decisions go to user.

## OUTPUT FORMAT

```markdown
# The Crucible: Review of: {experiment name}

## Panel Summary
{1-2 sentence verdict with reasoning}

## Socrates (Logical Validity)
{critique using socrates @xd framework}

## Hypatia (Measurement Validity)
{critique using hypatia framework: CRITICAL/IMPORTANT/ACCEPTABLE/VERDICT}

## Themis (Executive Relevance)
{critique using themis gate framework: would a VP approve this?}

## Archimedes (Operational Validity)
{critique using archimedes framework: FIELD CONCERNS/REPRODUCIBILITY/GENERALIZABILITY}

## Consensus Issues (raised by 2+ chairs)
1. {issue}: raised by {chairs}. {recommended fix}

## Verdict: {🟢/🟡/🟠/🔴} {PROCEED/REVISE/REFRAME/ABANDON}
{Justification in 2-3 sentences}

## Required Changes (if REVISE)
1. {change}
2. {change}
```

## WHEN TO USE

- Before approving any `@xd` experiment protocol (Step 3 gate)
- Before publishing benchmark results externally
- Before making architectural decisions based on A/B test outcomes
- When someone claims "X is better than Y" with data: stress-test the claim

## WHEN NOT TO USE

- Quick `@exp` single-metric tests (overkill)
- Purely qualitative assessments (The Crucible needs measurable claims)
- Post-hoc analysis of already-shipped features (too late, just measure outcomes)
```

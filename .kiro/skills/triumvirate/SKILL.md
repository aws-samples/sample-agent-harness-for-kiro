---
name: triumvirate
description: 'Three-stage judgment pass for revising an existing draft: fact-check (aletheia), impact and strategy review (chiron), executive gate (themis). Use when: ''triumvirate'', ''tribunal'', ''re-gate this'', ''sharpen this draft'', ''check facts + impact + exec''. Lighter than the communication gate: skips prior-comm search (hermes), for drafts that already have context established.'
metadata:
  agent: aletheia
  pipeline: aletheia → chiron → themis
  aliases:
  - triumvirate
  - tribunal
  - sharpen this draft
  - re-gate this
  - fact+impact+exec check
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# TRI: the three-lens re-check

Three-reviewer judgment pass for sharpening an existing draft before it ships. Three specialists with distinct mandates (truth, impact and strategy, executive readiness) ruling jointly on one piece of content.

Sibling to communication gate (`communication-gate`) (4-stage: hermes → aletheia → chiron → themis). Use the three-lens re-check instead of the communication gate when prior-communication context has already been established (e.g., mid-thread revision, re-drafting after a first pass) and a fresh hermes search would be redundant. Use the communication gate for a brand-new outbound draft with no prior context gathered yet.

## When to Use
- Revising a draft that already failed a prior gate and needs re-checking
- Sharpening a draft the user explicitly wants judged on facts, impact and exec readiness, skipping prior-comm search
- Manual trigger: "triumvirate", "run the triumvirate", "tribunal", "sharpen this draft", "re-gate this"
- Not a substitute for the communication gate on fresh, never-reviewed outbound drafts: those still need hermes first

## The three-lens re-check: Members

| # | Agent | Role | Focus |
|---|-------|------|-------|
| 1 | **aletheia** | Fact-Checker | Verifies every factual claim against the verified source facts provided; flags unsupported/overstated claims |
| 2 | **chiron** | Impact and strategy reviewer | Evaluates strategic framing, complexity signaling, cross-org influence, advisory depth; gives concrete upgrades |
| 3 | **themis** | Executive Gate | Clarity, impact, credibility, actionability from a time-constrained reader's perspective |

## Execution

Run all three stages **in parallel** (they judge independently, not sequentially) via a single `subagent` call with three stages and no `depends_on` between them. Each stage receives: the verified source facts and the draft under review.

### Stage: Fact-Check (aletheia)
```
use_subagent(agent_name="aletheia", query="Fact-check this draft against the verified source facts below. Flag any claim not directly supported. Return a verdict table + overall PASS/FAIL.\n\nVERIFIED SOURCE FACTS:\n{facts}\n\nDRAFT:\n{content}")
```
**Pass criteria:** Zero unsupported/overstated claims presented as settled fact.

### Stage: Impact and strategy review (chiron)
```
use_subagent(agent_name="chiron", query="Review this draft for impact and strategy framing: strategic framing, complexity signaling, cross-org influence, advisory depth. Score each 1-5, give concrete upgrade suggestions.\n\nCONTEXT:\n{context}\n\nDRAFT:\n{content}")
```
**Pass criteria:** Informational for routine/status content. Apply upgrades pragmatically, do not force strategic framing onto a simple operational update at the cost of clarity or authenticity.

### Stage: Executive Gate (themis)
```
use_subagent(agent_name="themis", query="gate: {content}\n\nContext: {context}")
```
**Pass criteria:** Average ≥ 3.5/5, no single dimension ≤ 2/5.

## Output Format

```
## Three-lens re-check review

### Fact-Check (aletheia): {PASS/FAIL}
{verdict table}

### Impact and strategy review (chiron): {score}/5
{dimension table + upgrade suggestions}

### Exec Gate (themis): {PASS/FAIL}
{dimension table}

### Fixes Applied
1. ...
2. ...

### Score (MANDATORY: always present)
Per-dimension 1-5 from each reviewer. When fixes are applied, show BEFORE vs AFTER:
`dimension | BEFORE | AFTER | note` + overall averages + the swing. Score message
content and attached documents separately. Never present fixes without the table.

### Sharpened Draft
{final content}
```

## Skip Conditions
| Condition | Action |
|-----------|--------|
| Draft has zero factual claims (pure logistics, no technical/product content) | Skip aletheia |
| Purely internal/routine (team chat ack, scheduling) | Skip chiron + themis, aletheia only |
| Fresh draft with no prior-comm context gathered | Use the communication gate instead: do not skip hermes silently |

## Related
- communication gate (`communication-gate`): full 4-stage pipeline for fresh outbound drafts
- `brain/knowledgebases/communication/`: underlying rules all three agents enforce

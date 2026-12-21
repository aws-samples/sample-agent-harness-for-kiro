---
name: communication-gate
description: 'Two-stage quality gate for outbound communications. Use when: ''CG'', ''QG'', ''comm check'', ''pre-send'', ''review email'', ''check this before sending''. Runs fact-check (hermes) then style review (calliope).'
metadata:
  agent: aletheia
  pipeline: hermes → aletheia → chiron → themis
  aliases:
  - CG
  - QG
  - comm check
  - pre-send
  - review email
  - check before sending
  - quality gate
  - comm gate
  - conclave
  - run the conclave
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# CG: the communication gate (Communication Gate)

Four-stage review pipeline for outbound communications. A council of specialist reviewers checks content before it is sent.

## When to Use
- Before sending any customer-facing email or chat message
- Before posting to external channels
- Before sharing documents with customers/leadership
- Manual trigger: "CG", "QG", "conclave", "run the conclave", "comm check"
- Automatic: triggered by SC (leadership) and BL workflows

## The communication gate: Members

| # | Agent | Role | Focus |
|---|-------|------|-------|
| 1 | **hermes** | Prior-Comm Researcher | Gathers prior thread context, tone precedent, relationship history |
| 2 | **aletheia** | Fact-Checker | Verifies every factual claim against live authoritative sources |
| 3 | **chiron** | Impact and strategy reviewer | Evaluates strategic framing, cross-org influence, complexity signaling |
| 4 | **themis** | Executive Gate | Readiness for a busy senior reader, word economy, actionability, time-to-value |

## Execution

### Stage 1: Prior Communication Search (hermes)

```
use_subagent(agent_name="hermes", query="Prior-comm search for this outbound message. Search chat DMs, email threads, and brain/people cards for the recipients. Find: (1) tone and formality level of prior exchanges, (2) any commitments already made, (3) relationship context. Recipients: {recipients}. Draft context: {brief_summary}")
```

**Output:** Context brief (tone precedent, prior commitments, relationship notes).
**Pass/Fail:** Informational only: feeds into subsequent stages.

### Stage 2: Fact-Check (aletheia)

```
use_subagent(agent_name="aletheia", query="Validate ALL factual claims in this draft using tools, web search, internal docs, and authoritative sources. For EVERY claim about: pricing, features, availability, dates, benchmarks, comparisons, links. Verify against the source. Follow brain/knowledgebases/communication/01_communication_rules.md (Rule 10: Brain Trust, Rule 11: Factual Claims). Report verdict table: CLAIM | SOURCE | VERDICT (VERIFIED/UNVERIFIED/INCORRECT). Draft:\n\n{content}")
```

**What it checks:**
- Product pricing (live AWS/vendor pricing pages)
- Technical specs (benchmarks, performance claims)
- Feature availability (GA vs preview, regions, dates)
- Comparison claims (vs competitors, vs alternatives)
- Links (do they resolve? are they the right doc?)
- Internal-only vs public classification (is NDA content marked?)

**Pass criteria:** Zero INCORRECT claims. Zero UNVERIFIED critical claims. All links valid.
**On FAIL:** Return to drafter with corrections. Re-run from Stage 2.

### Stage 3: Impact and strategy review (chiron)

```
use_subagent(agent_name="chiron", query="Review this outbound communication for impact and strategy framing. Evaluate across 4 dimensions: (1) Strategic Framing. Does it position AWS strategically, not just answer tactically? (2) Complexity Signaling: does it demonstrate deep technical understanding? (3) Cross-Org Influence: does it connect across teams/personas appropriately? (4) Advisory Depth: does it go beyond answering the question to advise on next steps? Follow brain/knowledgebases/communication/. Score each 1-5. If any dimension < 3, provide specific upgrade suggestions. Draft:\n\n{content}")
```

**Pass criteria:** All dimensions ≥ 3/5. Average ≥ 3.5/5.
**On FAIL:** Return upgrade suggestions. Re-draft and re-run from Stage 3.

### Stage 4: Executive Gate (themis)

```
use_subagent(agent_name="themis", query="gate: Evaluate this communication through the eyes of a busy senior reader. Score on 4 dimensions: (1) Signal-to-noise (no filler, every sentence earns its place), (2) Actionability (clear next steps, owners, dates), (3) Strategic altitude (right level of abstraction for audience), (4) Professional polish (grammar, formatting, flow). Score each 1-4. If average < 3.5, FAIL with top 3 improvements. Content:\n\n{content}")
```

**Pass criteria:** Average score ≥ 3.5/4.
**On FAIL:** Show score table + top 3 fixes. Apply fixes. Re-run Stage 4 only.
**MANDATORY scoring output:** always PRESENT the numeric per-dimension scores; on
any revise-and-re-review cycle show a BEFORE vs AFTER table
(`dimension | BEFORE | AFTER | note`) + overall averages + swing, scoring message
and attached docs separately. Capture BEFORE at first pass (measured, not
reconstructed). Never summarize fixes without the score table. (See steering
"Review-Loop Scoring Rule".)

## Pipeline Flow

```
                    ┌─────────┐
                    │  INPUT  │ (draft content)
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │ hermes  │ Prior-comm context
                    └────┬────┘
                         │ (context brief attached)
                    ┌────▼────┐
              ┌─NO──┤aletheia │ Fact-check
              │     └────┬────┘
              │          │ PASS
         Fix + retry     │
                    ┌────▼────┐
              ┌─NO──┤ chiron  │ impact review
              │     └────┬────┘
              │          │ PASS
         Upgrade + retry │
                    ┌────▼────┐
              ┌─NO──┤ themis  │ Exec gate
              │     └────┬────┘
              │          │ PASS
         Polish + retry  │
                    ┌────▼────┐
                    │  PASS   │ → Present to user
                    └─────────┘
```

## Quick Mode

For low-risk internal communications (team chat, acks, scheduling):
```
CG quick: {content}
```
Runs Stage 2 (aletheia) only. Skips hermes, chiron, themis.

## Skip Conditions

| Condition | Skip |
|-----------|------|
| Internal-only audience (team chat, notes) | Skip chiron + themis |
| No factual claims (opinion, ack, social) | Skip aletheia |
| Routine message (thanks, scheduling) | Skip all, no CG needed |
| Already verified in prior stage (re-run) | Skip hermes (context already gathered) |

## Communication Standards (MANDATORY)

All stages reference and enforce:
- `brain/knowledgebases/communication/01_communication_rules.md`: 11 rules
- `brain/knowledgebases/communication/03_pre_send_checklist.md`: 8-item checklist
- `brain/knowledgebases/communication/04_anti_patterns.md`: 12 patterns to avoid
- `brain/knowledgebases/communication/07_response_type_variants.md`: format matching
- `brain/knowledgebases/communication/08_tone_and_length_guide.md`: audience-appropriate tone

## Output Format

Final output presented to user:

```
## Communication gate review: {PASS/FAIL}

### Stage 1: Prior-Comm (hermes)
{context brief}

### Stage 2: Facts (aletheia): {PASS/FAIL}
| # | Claim | Source | Verdict |
|...|.......|........|.........|

### Stage 3: Impact and strategy review (chiron): {PASS/FAIL}
| Dimension | Score | Notes |
|...........|.......|.......|

### Stage 4: Exec Gate (themis): {PASS/FAIL}
| Dimension | Score |
|...........|.......|

### Recommended Changes (if any)
1. ...
2. ...

### Final Draft (with fixes applied)
{corrected content}
```

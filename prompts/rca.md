---
date: 2026-04-13
type: kiro-prompt
acronym: RCA
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Root Cause Analysis (RCA)

**Aliases**: rca, root cause, debug this, why is this broken, investigate bug

**Trigger**: `@rca` or say any alias above.

Systematic debugging methodology. Prevents guessing and ensures the actual root cause is found before a fix is attempted.

```
Root Cause Analysis: systematic debugging:

## Step 0: Define the Problem
State the problem precisely:
- What is the EXPECTED behavior?
- What is the ACTUAL behavior?
- When did it start? What changed?
- Is it reproducible? (always / intermittent / once)

## Step 1: Reproduce
Before investigating, reproduce the bug reliably:
- Find the minimal reproduction case
- Document exact steps, inputs, and environment
- If intermittent: identify conditions that increase frequency
- STOP if you cannot reproduce: you cannot debug what you cannot see

## Step 2: Isolate
Narrow the scope using binary search:
- Which component? (frontend / backend / infra / config / data)
- Which layer? (network / application / database / auth)
- Which change? (git bisect, deploy history, config diff)
- Add targeted logging at boundaries between components
- Each isolation step should HALVE the search space

## Step 3: Hypothesize
Form 2-3 specific, testable hypotheses:
- Each hypothesis must predict a specific observable outcome
- Rank by likelihood (most likely first)
- For each: "If X is the cause, then I should see Y when I do Z"
- NEVER fix based on a hypothesis alone: test it first

## Step 4: Experiment
Test each hypothesis with controlled experiments:
- Change ONE variable at a time
- Record: what you changed, what you expected, what happened
- Use a table:

| # | Hypothesis | Test | Expected | Actual | Verdict |
|---|-----------|------|----------|--------|---------|
| 1 | ... | ... | ... | ... | CONFIRMED / REJECTED |

- If all hypotheses rejected: return to Step 2 with new isolation data
- If confirmed: proceed to Step 5

## Step 5: Validate
Prove the root cause definitively:
- Can you CAUSE the bug by introducing the root cause?
- Can you PREVENT the bug by removing the root cause?
- Both must be true. If only one: you found a contributing factor, not the root cause.
- Check for multiple root causes (the first fix may reveal a second bug)

## Step 6: Fix and Verify
Implement the fix:
- Fix the ROOT CAUSE, not the symptom
- Verify the original reproduction case now passes
- Check for regressions (did the fix break anything else?)
- Add a test that would catch this bug if it recurs

## Step 7: Document
Record findings for future reference:
- Root cause (one sentence)
- How it was found (which experiment confirmed it)
- Fix applied
- Prevention: what would have caught this earlier?
  (better test, better monitoring, better validation, design change)
- If applicable: create a backlog item for systemic prevention

## Rules
- NEVER guess-and-fix. Every fix must be preceded by a confirmed hypothesis.
- NEVER change multiple things at once. One variable per experiment.
- ALWAYS record experiments. Memory is unreliable during debugging.
- If stuck after 5 failed hypotheses: step back, re-read the problem statement,
  consider whether your mental model of the system is wrong.
- Time-box: if no progress after 30 minutes, take a break or get a second opinion.
  Fresh eyes find bugs faster than tired persistence.
```

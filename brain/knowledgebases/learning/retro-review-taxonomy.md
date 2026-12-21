---
date: 2026-10-29
type: reference
pii: none
tags:
  - type/reference
  - scope/intelligence-layer
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Retro review taxonomy: triaging learned-rule candidates

A periodic (for example monthly) engineering review of everything the analyzer proposed since the
last review. It runs as an engine plus a rubric: the engine clusters candidates and pre-classifies
them deterministically; reviewers confirm or override; a human approves the change set.

## Pipeline
1. **Build:** load all pending candidates, cluster similar ones (on `trigger :: Do`), and match
   each cluster against everything that already covers behaviour: learned rules, steering rules and
   hook scripts.
2. **Pre-verdict:** deterministic triage per cluster (table below), each with a one-line reason.
3. **Batches:** reviewers (an LLM panel or you) read clusters in batches of about 40 and confirm or
   override the verdict.
4. **Merge:** combine verdicts into one change set.
5. **Human approve**, then **apply** through the promote step (`learning/promote.py --apply`).
6. **Close:** archive processed candidates (never delete; they are the only raw record), record
   WATCH items so recurrence is visible next time.

## Verdicts

| # | Verdict | Meaning | Action |
|---|---------|---------|--------|
| 1 | COVERED | an existing rule with a Do line already says this | close; optionally reinforce |
| 2 | ENFORCED | a hook already enforces it | close |
| 3 | NOISE | single occurrence, low or medium severity, no recurrence | close, keep on WATCH |
| 4 | REFINE | close to an existing rule that is missing a Do line or a nuance | edit the existing rule |
| 5 | SPLIT | one cluster holds two distinct patterns | split, then re-triage |
| 6 | GEM | uncovered and recurring (two or more sessions) or high severity with several candidates | add a new rule |
| 7 | GAP | uncovered, single session | hold on WATCH; promote if it recurs |

## Store hygiene
- Keep a hard cap on active learned rules (for example 50). At the cap, the unattended path may
  only reinforce; new rules wait for this review.
- Archive, never delete: retired rules and processed candidates move to an archive folder.
- Run a due-check at session start: "review due" when a month has passed or the store passes the cap.

## Related
- [[instinct-intelligence]] · `learning/review.py` (the pre-verdict engine in this kit)

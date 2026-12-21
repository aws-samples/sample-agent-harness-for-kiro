---
agents:
  primary: cassandra
  pipeline:
  - cassandra
date: 2026-04-01
type: workflow
acronym: LN
tags:
- type/workflow
- scope/system
pii: none
tier: quality
needs: []
description: Observations -> instincts -> evolution proposals -> pruning.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Learn (LN)

**Trigger**: `LN` or "learn", "what did I learn", "extract patterns"

Analyze session observations, update instincts, propose evolutions. Runs automatically during EOS: use LN for mid-session or on-demand analysis.

## Steps

All commands run from the kit root (or set `HARNESS_HOME`) and print JSON. With the loop off
(`"enabled": false` in `learning/config.json`), `analyze` and `promote` do nothing and say so.

### Step 1: Check state

```bash
python3 -m learning.loop status
```

Shows whether the loop is on, how many candidates are pending and how many rules are active.

### Step 2: Analyze observations

```bash
python3 -m learning.loop analyze
```

Reads `logs/observations.jsonl` and counts corrections, error-prone tools, frequent tools and
tool chains. It updates `logs/instinct-state.json` (confidence rises on repeats and decays each
week) and stages actionable candidates in `learning/state/pending/` (capped at `max_pending`).

### Step 3: Review candidates (dry run)

```bash
python3 -m learning.loop promote
```

Prints one merit decision per candidate (reinforce, accept, reject or hold) with an `id`, a
score and the nearest existing rule. Nothing is written.

### Step 3b: Approve the ones you agree with

```bash
python3 -m learning.loop promote --apply --approve <id> [--approve <id>] [--reject <id>]
```

Writes only the approved ids to the "## Auto-Learned" section of `learning/learned/global.md`.
`--apply` with no ids changes nothing. `--apply --interactive` asks y/n per candidate on a tty.

### Step 3c: Skill overlap (optional, read-only)

```bash
python3 -m learning.loop consolidate
```

Proposes merges of overlapping skills. It only proposes; you make any change by hand.

### Step 4: Present summary

Report to user:
- Loop on or off, N candidates pending, N rules active
- The decisions from Step 3, with ids
- Which ids were approved or rejected in Step 3b
- Any consolidation proposals from Step 3c

## Automation

- **EOS**: runs `analyze` and the `promote` dry run when the loop is on (`end-of-session.md`)
- **observe hook** (`hooks/observe.py`): captures tool calls to `logs/observations.jsonl` (PostToolUse)
- **prompt-capture hook** (`hooks/prompt_capture.py`): captures user prompts (UserPromptSubmit)
- **Monthly**: `python3 -m learning.loop review` writes a pre-verdict ledger for a human to read

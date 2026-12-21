---
agents:
  primary: hephaestus
  pipeline:
  - hephaestus
date: 2026-03-16
type: process
acronym: AS
tags:
- type/process
- status/active
pii: none
tier: daily-ops
needs:
- ticketing
description: 'Brain <-> task tracker sync: propose-only creates, completion detection, fuzzy dedup.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# The task tracker Bidirectional Sync Rules (AS)

## What syncs TO the task tracker (propose creates)

| Source | Condition | Auto-propose? |
|--------|-----------|---------------|
| Task radar (chat @mentions) | Confidence >= 0.8, not already on the task tracker | Yes |
| Meeting note action items | Assigned to the user, has due date or owner | Yes |
| Strategic Priorities items | Explicitly assigned to the user | Yes |
| Internal harness dev tasks | Never | No |
| the scheduler automation tasks | Never | No |

## What syncs FROM the task tracker (detect completions)

| Signal | Condition | Auto-propose close? |
|--------|-----------|-------------------|
| Brain project card says "completed" | Matching the task tracker task open | Yes |
| Brain backlog item checked off | Matching the task tracker task open | Yes |
| No brain activity in 30+ days | the task tracker task still open | Flag as stale |

## Field Mapping (brain -> the task tracker)

| Brain Field | the task tracker Field | How |
|-------------|-------------|-----|
| Source (chat/email/SP) | Notes | Include provenance |
| Account (from `cfg('tracker.accounts')`) | entity custom field | Pattern match |
| Project link | Project custom field | Map to enum |
| People mentioned | STL custom field | Map to enum |
| Priority (from context) | Priority custom field | Default: Medium |
| Section | Scope (if active) or Backlog (if waiting) | From context |

## Matching Rules (dedup)

A brain task matches an task tracker task if:
1. Title similarity > 70% (fuzzy match on key words)
2. OR source_id matches (for email-sourced tasks)
3. AND same entity (if known)

## Human-in-the-loop

All proposed changes are presented as a table for approval. Nothing is created or closed without explicit confirmation.

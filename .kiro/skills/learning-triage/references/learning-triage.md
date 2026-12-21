---
agents:
  primary: cassandra
  pipeline:
  - cassandra
date: 2026-03-28
type: workflow
acronym: LT
tags:
- type/workflow
- status/active
pii: none
tier: quality
needs: []
description: Triage learning discoveries into the backlog or skip with a reason.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Learning Triage (LT)

> Evaluate upstream discoveries and route to the harness backlog or the scheduler's inbox.

## Trigger
- After `scan_example_repos()` completes (automated, weekly)
- After the scheduler weekly discovery task completes (Friday ~14:00)
- Manual: "triage learning findings" or "LT"

## Agent
`harness-learning-triage`: specialist for harness vs scheduler routing decisions.

## Steps

### 1. Gather findings
- Read `knowledgebases/examples-changelog.md` (latest scan section)
- Read any new files in `the scheduler/inbox/` with `source/upstream` tag
- Read `knowledgebases/examples-manifest.md` → Ideas to Evaluate table

### 2. Evaluate each finding
For each finding with interesting files or commit messages:

| Question | If Yes |
|----------|--------|
| Does it improve brain search, sync, or retrieval? | → the harness |
| Does it improve workflows, reporting, or data sources? | → the harness |
| Does it improve agent orchestration, daemon, or Strands? | → the scheduler |
| Does it improve runtime guardrails or safety? | → the scheduler |
| Does it affect MCP protocol or security? | → Both |
| Is it just a version bump or marketing? | → Skip |

### 3. File items
- **the harness**: Create the task list item in harness Backlog list via `tasks` MCP
  - Title: `DEV-NNN: <descriptive title>`
  - Body: source URL, what it does, why it matters, effort estimate
  - Priority: high/normal/low based on impact
- **the scheduler**: Create markdown file at `$SCHEDULER_HOME`
  - YAML: date, type: feature-request, status: open, requestor: zeus
  - Body: source, what, why, action steps
- **Skip**: No action, log reason

### 4. Update manifest
- Add new repos/sources to Watch List in `examples-manifest.md`
- Add new ideas to Ideas to Evaluate table
- Move any adopted patterns to Adopted Patterns table

### 5. Report
Output: "N findings triaged: X→the harness, Y→the scheduler, Z→skipped"

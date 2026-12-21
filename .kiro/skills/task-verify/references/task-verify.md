---
agents:
  primary: hephaestus
  pipeline:
  - hephaestus
date: 2026-03-20
type: workflow
acronym: TV
tags:
- type/workflow
- status/active
pii: none
tier: daily-ops
needs:
- ticketing
- chat
- mail-calendar
description: Verify task completion claims against chat, mail and git evidence.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Task Verify (TV)

Cross-reference outstanding tasks against sent items and chat outbound to confirm what is actually done vs still open.

## Trigger
"TV", "task verify", "verify tasks", "what's actually done"

## Steps

1. Pull current task lists: the task list (all lists) + the task tracker (my tasks)
2. Pull outbound signals: email sent items (last 7 days) + chat messages from:<alias>
3. For each open task, search outbound for evidence of completion:
   - Email reply sent to the relevant thread
   - chat message confirming delivery
   - Git commit matching the task description
   - The docs store document uploaded
4. Present findings as a table:

| Task | Source | Evidence Found | Status |
|------|--------|---------------|--------|
| Reply to the user | the task list | Sent email Mar 19 18:29 | DONE -- mark complete |
| Project Gamma follow-up | the task tracker | chat msg to a teammate Mar 19 | DONE -- mark complete |
| Ops incident follow-up | the task list | No evidence | STILL OPEN |

5. Offer to mark verified-complete tasks as done in the task list/the task tracker

## Data Sources
- `brain/knowledgebases/mail-pulse.md` (Recently Sent section)
- `knowledgebases/chat-pulse.md` (outbound messages)
- `brain/knowledgebases/task-radar.md`
- `brain/knowledgebases/task-radar.md`

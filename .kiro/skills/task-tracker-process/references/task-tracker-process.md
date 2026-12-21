---
agents:
  primary: hephaestus
  pipeline:
  - hephaestus
date: 2026-03-13
type: process
acronym: AP
tags:
- type/process
- status/active
pii: none
tier: daily-ops
needs:
- ticketing
description: 'Task tracker hygiene: required fields, weekly health report, duplicate prevention.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# The task tracker Process & Tech Improvements (AP)

## Common problems this process prevents

1. Tasks created without collaborators (create_task only sets assignee, followers need separate API call)
2. Tasks left in Backlog when actually In Progress (section move is a separate API call we skipped)
3. Internal project tasks missing due dates (focused on customer deadlines only)
4. No creation checklist -- each task created ad-hoc without field validation
5. No weekly review automation to catch drift

## Tech Changes Required

### T1: Task creation helper (sync_brain.py)
Add `create_tracker_task()` that enforces required fields:
- name, notes, assignee, due_on, section, custom_fields, collaborators
- Validates: due_on present, at least 1 collaborator for customer tasks, section != Backlog for active work
- Returns checklist of what was set vs skipped

### T3: Weekly the task tracker health report (sync_brain.py)
`write_tracker_health()` generates report checking:
- Tasks with no due date (flag if customer-facing)
- Tasks with no collaborators (cross-ref brain people-index)
- Tasks in wrong section (brain says active, the task tracker says Backlog)
- Orphan subtasks (parent completed but subtask open)
- Stale tasks (no update in 30+ days)
Schedule: Friday 15:00 via the scheduler, before weekly-update update

### T4: Brain-to-the task tracker field mapping
When brain knows collaborators (from people-index project links), auto-suggest them during task creation. Map: project card STL -> the task tracker collaborator GIDs.

## Process Changes Required

### P1: Task creation checklist
Before creating any task-tracker task, verify:
- [ ] Name is clear and actionable
- [ ] Notes include context and source
- [ ] Due date set (or explicitly marked "ongoing")
- [ ] Section matches actual status (Backlog/Scope/In Progress)
- [ ] Collaborators added (anyone who needs visibility)
- [ ] Custom fields set (entity, project, owner, priority; names from config)
- [ ] Parent task linked (if this is a subtask)

### P2: Weekly the task tracker review (Friday)
1. Run task-tracker health report
2. Review flagged items
3. Update stale tasks
4. Verify section accuracy
5. Feed into weekly-update update

### P3: Duplicate prevention
Before creating a task, search existing tasks by name similarity. Flag potential duplicates.

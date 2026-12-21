---
date: 2026-03-25
type: kiro-prompt
acronym: TC
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# TC: Create a task with dedup check across the task tracker, the task list, and backlog

**Aliases**: task create, new task, create task, add task

**Trigger**: `@tc` or say any alias above.

Create a task with dedup check across the task tracker, the task list, and backlog. Best used with hephaestus agent.

```
Create a task for {description}. Follow this procedure:

1. DEDUP CHECK: Search the task tracker (list_tasks), the task list (tasks), and projects/backlog.md for similar items
2. If duplicate found: show match, ask whether to update existing or create new
3. CLASSIFY: Assign Eisenhower quadrant (Q1-Q4) based on urgency + importance
4. CREATE in the right system:
   - Customer action items → the task tracker (project from `cfg('tracker.default_project')`)
   - Personal/dev items → the task list (appropriate list) or backlog.md
   - Automated/scheduled → the scheduler (a cron job, draft-only for anything outbound)
5. ENRICH: Add due date, impact dimensions tag, entity, project reference (fields from config)
6. CONFIRM: Show created task with all fields

Always set a due date. Always tag impact dimensions.
```

---

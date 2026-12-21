---
date: 2026-03-25
type: kiro-prompt
acronym: TR
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# TR: Cross-system task review and audit across the task tracker, the task list, and backlog

**Aliases**: task review, audit tasks, cross-system review, task audit

**Trigger**: `@tr` or say any alias above.

Cross-system task review and audit across the task tracker, the task list, and backlog. Best used with hephaestus agent.

```
Run a cross-system task audit:

1. Pull all open tasks from the task tracker, the task list (all lists), and projects/backlog.md
2. Cross-reference for duplicates (same task in multiple systems)
3. Check for orphans (task in one system, not tracked in others)
4. Check for staleness (no update in 14+ days)
5. Check for missing fields (no due date, no impact dimensions, no assignee)
6. Present Eisenhower quadrant view with issues flagged

Output: table with Task | System | Due | Quadrant | Issues
```

---

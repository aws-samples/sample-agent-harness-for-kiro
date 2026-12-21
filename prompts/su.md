---
date: 2026-03-20
type: kiro-prompt
acronym: SU
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Standup (SU)

**Aliases**: standup, daily update, what did I do, daily status, status update

**Trigger**: `@su` or say any alias above.

```
Generate a concise daily standup update:
1. git log --since=yesterday --oneline (commits since last working day)
2. Check completed the task list items (all lists) from today
3. Check the task tracker tasks moved to Complete today
4. Check sent emails and chat messages for key actions taken
Present as:
- DONE: what was completed
- IN PROGRESS: what's actively being worked on
- BLOCKED: anything waiting on others
- NEXT: top 3 priorities for today/tomorrow
```

---

*Add new prompts as patterns emerge from daily work.*

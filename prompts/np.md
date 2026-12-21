---
date: 2026-03-20
type: kiro-prompt
acronym: NP
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# New Project Familiarization (NP)

**Aliases**: get familiar, onboard, new project, explore project, learn this codebase

**Trigger**: `@np` or say any alias above.

Use when opening a project for the first time or after a long absence. Heavier than #2, lighter than #1.

```
Get familiar with {project}. Run through this checklist:

1. Read README* -- what is this, how to set up, how to run
2. Directory tree (depth 2) -- understand the layout
3. git log --oneline -10 -- recent activity and contributors
4. git status + git stash list -- anything in-flight
5. Read steering docs if present (.kiro/steering/, .kiro/specs/, docs/)
6. Check for TODO/backlog/task lists -- what is planned vs done
7. If inbox/ exists, read open items -- pending requests, feature asks, unresolved items
8. If docs/webreport* or reports/ exists, read the latest output
8b. If AWS project: list-stacks, check deployed state vs design
9. Scan for TODO/FIXME/HACK in source -- known rough edges

Summarize as concise bullets:
- What this project does (1-2 lines)
- Tech stack and key integrations
- Current state: working / WIP / broken
- What was last worked on and by whom
- Uncommitted or stashed work
- Open inbox items (pending requests, unresolved)
- Deployment state (if applicable)
- Top 3 recommended next actions
```

---

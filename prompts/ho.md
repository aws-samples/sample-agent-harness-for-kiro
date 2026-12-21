---
date: 2026-03-25
type: kiro-prompt
acronym: HO
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# HO: Guide for switching to the right specialized agent when current agent cannot handle the request

**Aliases**: handoff, switch agent, wrong agent, delegate

**Trigger**: `@ho` or say any alias above.

Guide for switching to the right specialized agent when current agent cannot handle the request.

```
You've reached the boundary of the current agent's capabilities. Here are the specialized agents available:

| Agent | Invoke With | Best For |
|-------|------------|----------|
| zeus | kiro-cli chat --agent zeus | Full orchestration, complex multi-step tasks, workflows |
| hermes | kiro-cli chat --agent hermes | "What do we know about X?", cross-reference, research |
| calliope | kiro-cli chat --agent calliope | Draft/send customer emails with comm standards |
| hephaestus | kiro-cli chat --agent hephaestus | Create/update/close tasks in the task tracker, the task list, the scheduler |
| clio | kiro-cli chat --agent clio | weekly update updates, monthly reports, weekly reports |
| iris | kiro-cli chat --agent iris | Triage inbox, classify messages, surface action items |

Switch by starting a new session with the appropriate agent.
```

---

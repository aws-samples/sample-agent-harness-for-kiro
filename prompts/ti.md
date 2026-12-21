---
date: 2026-03-25
type: kiro-prompt
acronym: TI
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# TI: Run full inbox triage with 4-tier classification

**Aliases**: triage inbox, inbox triage, what needs attention, check messages

**Trigger**: `@ti` or say any alias above.

Run full inbox triage with 4-tier classification. Best used with iris agent.

```
Triage all incoming communications. Follow this procedure:

1. FETCH email inbox (email_inbox limit=20 unreadOnly=true)
2. FETCH chat mentions (search_messages query="to:<alias>" last 20)
3. CLASSIFY each message into 4 tiers:
   - SKIP: automated, bot, noreply → count only
   - INFO: FYI, CC-only, announcements → one-line summary
   - MEETING: scheduling, links, rooms → cross-ref calendar
   - ACTION: direct questions, asks, deadlines → check if tracked in the task tracker/the task list
4. For ACTION items: check the task tracker + the task list for existing tracking
5. Present triage table:
   | Tier | From | Subject/Channel | Recommended Action |

Flag: items needing response, untracked action items, calendar conflicts.
```

---

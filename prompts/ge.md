---
date: 2026-03-25
type: kiro-prompt
acronym: GE
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# GE: Generate this week's weekly update from all brain sources

**Aliases**: generate weekly-update, write weekly-update, weekly-update update, weekly weekly-update

**Trigger**: `@ge` or say any alias above.

Generate this week's weekly update from all brain sources. Best used with clio agent.

```
Generate this week's weekly update. Follow this procedure:

1. READ calendar events for this week (calendar_view)
2. READ sent emails for this week (email_search folder=sentitems)
3. READ completed the task tracker tasks (list_tasks completed_since=MONDAY)
4. READ meeting notes from this week (meeting-notes/)
5. READ chat activity (search_messages from:{user.chat_handle})
6. CLASSIFY each item by impact dimensions
7. ASSEMBLE into weekly update format:
   - One section per impact dimension from `config/impact-dimensions.yaml`: [items]
   - Forward Look: [next week items from calendar + the task tracker deadlines]
8. POLISH: concise bullets, no filler, factual only
9. Present draft for review before posting to chat
```

---

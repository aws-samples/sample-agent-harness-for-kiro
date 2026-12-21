---
date: 2026-03-25
type: kiro-prompt
acronym: DE
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# DE: Draft a customer email following communication standards

**Aliases**: draft email, draft reply, write email, compose email, email draft

**Trigger**: `@de` or say any alias above.

Draft a customer email following communication standards. Best used with calliope agent.

```
Draft an email for {context}. Follow this procedure:

1. READ recipient context from people/ cards (if they exist)
2. DETERMINE tone tier: formal (new contact), professional (established), casual (close colleague)
3. APPLY all 8 communication rules from brain/knowledgebases/communication/01_communication_rules.md
4. STRUCTURE: greeting → context → substance → next steps → sign-off
5. CHECK against anti-patterns (04_anti_patterns.md)
6. RUN pre-send checklist (03_pre_send_checklist.md)

Present the draft with:
- Recipient, subject line, tone tier
- The draft body
- Checklist results (pass/warn/fail per item)
- [Send] [Edit] [Discard] options

NEVER send without completing the checklist.
```

---

---
date: 2026-03-25
type: kiro-prompt
acronym: QG
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# QG: Run the pre-send quality gate checklist on an email draft

**Aliases**: quality gate, pre-send check, email check, review email, check draft

**Trigger**: `@qg` or say any alias above.

Run the pre-send quality gate checklist on an email draft. Best used with calliope agent.

```
Review the current email draft against the full pre-send checklist.

Read brain/knowledgebases/communication/03_pre_send_checklist.md and check every item:
- Greeting appropriate for relationship?
- No fabricated experience claims?
- All facts sourced and verifiable?
- Tone matches recipient tier?
- No anti-patterns (04_anti_patterns.md)?
- Sign-off appropriate?
- Attachments mentioned are attached?
- CC list correct?

Report: PASS / WARN (with details) / FAIL (with blocking issues)
```

---

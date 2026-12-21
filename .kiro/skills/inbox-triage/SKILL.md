---
name: inbox-triage
description: 'Triage incoming communications. Use when: ''IT'', ''inbox triage'', ''triage email'', ''CE'', ''comm triage''. Scans email folders, the docs store, chat channels.'
metadata:
  agent: iris
  pipeline: iris
  skill_rules: skill-rules.md
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# IT: Inbox Triage

## Execution
1. **Read `skill-rules.md` FIRST**: contains hard rules for staleness detection, resolution verification, and expired deadline handling
2. Read and execute `references/inbox-triage.md`
3. Before classifying any chat thread reply as an action item: apply the Staleness Gate from skill-rules.md


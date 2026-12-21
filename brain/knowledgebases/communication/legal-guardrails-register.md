---
date: 2026-11-10
type: template
pii: none
tags:
  - type/template
  - scope/communication
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Legal guardrails register (template)

An empty register you fill in from your own counsel and policies. The harness ships the format,
not the rules: legal guidance is organization-specific and must come from your legal team.
The drafter applies the register; a warn-only lint can check the testable rows.

## Format

| # | Rule id | Testable statement | Severity | Do | Don't | Pre-send check |
|---|---------|--------------------|----------|----|-------|----------------|
| 1 | LG-01 | <e.g. no unreleased product detail in external content> | high | <approved wording> | <banned wording> | <how to verify before sending> |
| 2 | LG-02 | <e.g. no customer name without written permission> | high | | | |
| 3 | LG-03 | <e.g. no absolute guarantees ("guarantee", "100%")> | medium | "designed to", "helps" | "ensures", "guarantees" | grep the draft |

Severity key: **high** = block the send until fixed; **medium** = fix or justify; **low** = advisory.

## How to use
1. Add one row per rule, each with a statement a reviewer can check as true or false.
2. Put word swaps (Do / Don't) in the row so a linter can read them.
3. Add a "pre-send legal check" step to [[03_pre_send_checklist]] that walks the high rows.
4. Review the register with counsel on a schedule; record the review date in the frontmatter.

## Related
- [[comm-standards]] · [[01_communication_rules]]

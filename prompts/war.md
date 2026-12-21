---
date: 2026-03-20
type: kiro-prompt
acronym: WAR
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Well-Architected Review Prep (WAR)

**Aliases**: war prep, well-architected review, war, prepare war

**Trigger**: `@war` or say any alias above.

Prepare for a Well-Architected Review with a customer.

```
Prepare a Well-Architected Review for {customer/workload}:

1. CONTEXT GATHERING
   - What workload is being reviewed? (name, purpose, architecture overview)
   - Which pillars are in scope? (default: all 6, but customer may prioritize)
   - What is the customer's primary concern? (cost, reliability, security, etc.)
   - Any prior WAR results to compare against?

2. QUESTION SELECTION
   - Read the relevant pillar files from knowledgebases/well-architected/
   - For each in-scope pillar, list the questions grouped by best practice area
   - Highlight questions most relevant to the customer's stated concerns
   - Flag questions likely to surface findings based on known architecture

3. PREP SHEET
   Generate a meeting-ready prep sheet with:
   - Workload summary (1 paragraph)
   - Pillar-by-pillar question list with priority markers
   - Known architecture context (from brain, chat, email, prior meetings)
   - Potential risk areas to probe
   - AWS Well-Architected Tool link for formal recording

4. POST-REVIEW
   After the review session:
   - Document findings by question ID (e.g., "REL 9: No automated backups")
   - Classify each finding: High Risk / Medium Risk / Improvement
   - Generate action items with owners and timelines
   - Save to meeting-notes/ with WAR tag

Present the prep sheet for review before the meeting.
```

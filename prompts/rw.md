---
date: 2026-03-20
type: kiro-prompt
acronym: RW
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Report Writing (RW)

**Aliases**: write report, report, compete report, technical report, document, write doc

**Trigger**: `@rw` or say any alias above.

Write an external-facing report, compete analysis, or technical document with full verification.

```
Write a report on {topic} for {audience}:

1. BRAIN SEARCH
   - Search knowledgebases/ for existing content on this topic
   - Search compete/ for competitive intelligence if relevant
   - Check meeting notes, chat, email for recent discussions
   - Note the date of every brain source found (staleness awareness)

2. EXTRACT CLAIMS
   - List every factual claim from brain data you plan to use
   - Classify each as: static fact / dynamic fact / competitive / numeric
   - Dynamic facts, competitive claims, and numbers MUST be verified live (Rule 10)

3. LIVE VERIFICATION
   - For each perishable claim, fetch the current source:
     - Region counts → AWS regional services page
     - Pricing → AWS pricing page
     - Feature status → AWS What's New or service docs
     - Performance → benchmarks or documentation, not marketing
     - Competitive → check BOTH vendor's current docs
   - Mark each claim: Verified / Updated / Unverifiable / Stale Risk
   - Drop or flag any claim you cannot verify

4. DRAFT
   - Follow all communication standards (brain/knowledgebases/communication/)
   - Lead with key findings
   - Cite sources for every factual claim with [N] references
   - State verification date for perishable claims
   - Flag any unverified claims explicitly

5. VERIFICATION TABLE
   - Include a claim verification scorecard (internal, not in final doc):

   | Claim | Brain Source | Live Source | Status |
   |-------|-------------|------------|--------|
   | X regions | compete/<service>.md | AWS regions page | Updated (was N, now M) |

6. REVIEW
   - Run pre-send checklist (including Brain Verification section)
   - Check: would a knowledgeable colleague find errors?
   - Check: are competitive claims fair and current?

Present the draft + verification table for review.
```

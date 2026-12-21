---
date: 2026-10-20
type: lesson
tags:
  - type/lesson
  - domain/presentation
  - scope/customer-safety
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Lesson: on a first engagement, ask, don't assert (anti-fabrication)

Reach for this whenever you build a customer-facing artifact (deck, email, doc, report) for an
engagement where you have not yet seen the customer's environment.

## The failure it prevents (synthetic example)
Imagine a first-meeting deck that asserts the customer's estate: their virtualization platform, a VM
count, a data-centre exit programme and a specific legacy application, all copied from an unsourced
brain card. Presenting invented specifics to senior architects is a credibility landmine (one wrong
detail and the room stops trusting everything), and it is fabrication.

## The rule
1. **Ask, don't assert.** On a first engagement, put zero specific estate claims on a slide. Use
   generic archetypes plus discovery questions ("where does your delivery lifecycle wait? we map it
   together; we don't assume"). Let the customer fill in the specifics in the room.
2. **Every specific needs a citable source.** If you cannot cite it (a public doc, a verified
   artifact, the customer's own words in an email or meeting), it does not go on the slide.
3. **Proof slides are only as good as their sourceable rows.** Never invent evidence to fill a
   shape. If real engagements do not support an honest wins table, drop the table and let the user
   decide on scope; keep strong public proof points instead.
4. **Flag the source, not just the claim.** When a brain card contains unverified customer
   specifics, mark the card `[UNVERIFIED]` so it can never be silently reused.

## How it is enforced (structural, not discretionary)
- A deck scorecard check greps a configurable list of stale or unsourced claims (advisory row).
- The fact-checking agent (aletheia) owns the judgment call on any specific or perishable claim.
- The brain trust rule in the steering: customer facts not traced to a customer-confirmed source
  become discovery questions marked `[UNVERIFIED]`.

## Related
- [[01_communication_rules]] (Rule 10, brain trust) · [[lesson-generated-artifact-whole-file-gate]]

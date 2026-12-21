---
date: 2026-03-25
type: kiro-prompt
acronym: SK
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# SK: Skeptic Review

**Aliases**: skeptic, challenge this, devil's advocate, question this, premortem, steelman, harden

**Trigger**: `@sk` or say any alias above.

Adversarial review to harden designs, plans, emails, and reports. Best used with socrates agent. 4 modes available.

```
Run a skeptic review on {input}. Specify mode with prefix:

- "challenge: {X}": Devil's advocate. Attack assumptions, find weaknesses.
- "question: {X}": Socratic method. Ask progressive questions, expose gaps.
- "premortem: {X}": Assume it failed. Why? Generate failure scenarios.
- "steelman: {X}": Build strongest version, then find remaining weaknesses.

Default (no prefix): challenge mode.

Output: structured review with steel-man, assumptions, challenges, blind spots,
risk rating, and actionable improvements.

For ANY mode reviewing customer-facing content:
- **Quick Fact Check**: For each factual claim in the input, run `local_rag_search("{claim keywords}")`
  to verify against indexed brain data. Flag claims with NO supporting evidence as ⚠️ UNVERIFIED.
  This catches: wrong dates, incorrect attendee counts, fabricated outcomes, stale information.
```

---

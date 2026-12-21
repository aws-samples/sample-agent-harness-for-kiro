---
name: data-presentation
description: 'Visualize and present analytical findings for a decision-making audience. Use when: ''present the findings'', ''visualize this'', ''build the data report'', or as ptolemy''s @present stage. Matches chart type to the relationship shown, applies honest-chart design principles, builds an explicit narrative, and routes exec output through the review gates.'
metadata:
  agent: ptolemy
  pipeline: ptolemy (@present) -> themis (exec gate) -> apelles (visual review)
  aliases:
  - present the findings
  - visualize this
  - build the data report
  - data storytelling
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Data Presentation (@present)

Run by **ptolemy**.

## When to Use
- Turning a completed analysis into a report, deck, or dashboard
- Any time analytical findings need to land with an audience

## Procedure
1. **Chart selection**: match each chart to the relationship it shows:
   amounts / distributions / proportions / associations / time / uncertainty.
2. **Design bar**: proportional ink, redundant coding (color + one more
   channel), honest axes, appropriate color scales, titles that state the
   finding (not just name the variables).
3. **Narrative**: lead with the answer; show uncertainty where it exists;
   build complex figures up incrementally.
4. **Deliverable**: markdown report, or hand off to athena @present (deck) /
   PP (HTML deck).
5. **Gates**: route any exec/customer-facing output through themis (exec
   readiness) and apelles (visual review) before final.
6. Write `analyses/{name}/05-report.md` + chart assets.

## Output
A decision-ready report/deck: headline-first, honestly visualized, uncertainty
shown, every claim traceable to the analysis.

## Rules
- Never present a correlation as causation.
- Always show uncertainty on a derived estimate.
- Every chart passes the proportional-ink / honest-axis bar.

## Related
- `data-analysis` · `visual-review` · `presentation-builder` · `corpus-analysis`

---
date: 2026-04-01
type: kiro-prompt
acronym: EXP
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Experiment (@exp)

**Aliases**: experiment, run experiment, A/B test, controlled test

**Trigger**: `@exp` or say any alias above.

Run a controlled experiment with standardized methodology.

```
Design and execute a controlled experiment:

## 1. HYPOTHESIS
State clearly: "If we [change X], then [Y will happen], because [reasoning]."
- Independent variable (what you change)
- Dependent variable (what you measure)
- Controlled variables (what stays the same)

## 2. BASELINE
Before changing anything:
- Document current state (code, config, metrics)
- Run baseline measurement (save results as baseline-{date}.md)
- Take snapshot: `git stash push -- <your paths>` (scoped, never a bare `git stash` in a shared tree) or git branch experiment/{name}

## 3. WORKSPACE
- Create isolated workspace: git checkout -b experiment/{name}
- If comparing approaches: set up A/ and B/ directories
- Budget: set --limit flag or max iterations before stopping
- For long-running experiments: use nohup or tmux for session survival

## 4. EXECUTION
For each variant:
1. Apply the change
2. Run the test (same inputs, same environment)
3. Record: start time, end time, resource usage, output quality
4. Save raw output to experiments/{name}/{variant}-output.md

If A/B comparison:
- Run A first, record all metrics
- Reset to baseline
- Run B, record same metrics
- Never run both simultaneously (confounding)

## 5. METRICS (10 dimensions, scored 1-5, total /50)
Score each variant on these dimensions (1-5 scale):

| Dimension | Variant A | Variant B | Notes |
|-----------|-----------|-----------|-------|
| Correctness | | | Does it produce the right result? |
| Completeness | | | Does it cover all cases? |
| Code quality | | | Clean, maintainable, documented? |
| Performance | | | Speed, resource usage |
| Reliability | | | Consistent across runs? |
| Error handling | | | Graceful failures? |
| Security | | | No new vulnerabilities? |
| Maintainability | | | Easy to update/extend? |
| Documentation | | | Self-documenting? |
| WAR compliance | | | Meets Well-Architected principles? |

Total: /50 per variant

## 6. ANALYSIS
- Compare totals: which variant wins overall?
- Identify dimensions where the loser excels (trade-offs)
- Statistical significance: if metrics are close (<10%), declare inconclusive
- Document surprises and unexpected findings

## 7. REPORT
Generate: experiments/{name}/report.md

Structure:
- Hypothesis (restated)
- Method (what was tested, how)
- Results (metrics table, comparison)
- Conclusion (which approach, why, caveats)
- Recommendations (next steps, follow-up experiments)
- Artifacts (links to code, outputs, baselines)

If generating PDF: use pandoc or markdown-pdf.
```

---

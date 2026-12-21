---
name: data-analysis
description: 'Derive insight from cleaned data: descriptive stats, group breakdowns, classification/tagging, and correlation/time-series analysis. Use when: ''analyze this data'', ''what does this tell us'', ''classify these documents'', ''correlate'', or as ptolemy''s @analyze stage. Pre-states the analysis plan, reports all planned results, never conflates correlation with causation.'
metadata:
  agent: ptolemy
  pipeline: ptolemy (@analyze)
  aliases:
  - analyze this data
  - what does this tell us
  - classify these documents
  - correlation analysis
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Data Analysis (@analyze)

Run by **ptolemy**.

## When to Use
- After cleaning (`data-cleaning`)
- Descriptive summaries, categorization/tagging, relationship analysis

## Procedure
1. **Restate the question(s)** and the analysis plan BEFORE computing (anti-fishing).
2. **Descriptive first**: summary statistics, group-wise breakdowns (groupby),
   distributions.
3. **Classification / tagging**: state method + preprocessing
   (standardize/balance/impute) + how a label can be explained. Naive Bayes
   is the strong text baseline; KNN the general baseline.
4. **Relationships**: correlation/association: ALWAYS state correlation !=
   causation; flag confounders. Hand genuine causal questions to galileo.
5. **Time-indexed metrics**: adjust (calendar/volume), decompose
   (trend/seasonal/residual) before claiming a trend.
6. Write `analyses/{name}/03-analysis.md`, every number traceable to clean data.

## Output
Analysis doc with pre-stated plan, all planned results, effect sizes/strength
where relevant, and explicit confounder/causation caveats.

## Rules
- Pre-state the plan; report ALL planned results, not just favorable ones.
- Every number reproducible from cleaned data + stated method (python3 only).
- Correlation is never causation unless a controlled experiment supports it.

## Related
- `data-cleaning` · `anomaly-detection` · `data-presentation` · `corpus-analysis`

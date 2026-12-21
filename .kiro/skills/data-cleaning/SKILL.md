---
name: data-cleaning
description: 'Clean and wrangle a dataset or extracted corpus into a tidy, analyzable shape. Use when: ''clean this data'', ''wrangle'', ''tidy the data'', ''data cleaning'', or as ptolemy''s @clean stage. Produces tidy data (one row per observation, one column per variable, one value per cell) plus an auditable cleaning log.'
metadata:
  agent: ptolemy
  pipeline: ptolemy (@clean)
  aliases:
  - clean this data
  - wrangle
  - tidy the data
  - data cleaning
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Data Cleaning & Wrangling (@clean)

Run by **ptolemy**.

## When to Use
- After a profile exists (`data-profiling`), before analysis
- Any time raw/extracted data is not yet in tidy shape

## Procedure
1. **Target shape**: one row per observation, one column per variable, one
   value per cell.
2. **For text corpora**: extract structured records (row per document/
   section/entity); plan tokenization/normalization if text features needed.
3. **Reshape**: fix wide/long/compound-cell issues; coerce types explicitly
   after any split/parse (parsed text defaults to string).
4. **Missing data**: decide drop vs. impute per the reference and STATE which
   and why for each affected field. Never silently drop rows.
5. **Cleaning log**: record every transformation in order, with rationale and
   row-count impact at each step.
6. Write cleaned data to `analyses/{name}/clean/`, log to
   `analyses/{name}/02-cleaning-log.md`.

## Output
Tidy cleaned dataset + a reproducible, auditable cleaning log.

## Rules
- Reproducible + auditable: someone else must re-run and get the same result.
- Every dropped/imputed value is a documented decision, not an accident.
- Use python3 for all transformations; never hand-edit data values.

## Related
- `data-profiling` · `data-analysis` · `corpus-analysis`

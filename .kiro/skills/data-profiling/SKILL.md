---
name: data-profiling
description: 'Profile a dataset or document corpus before analysis. Use when: ''profile this data'', ''what''s in this corpus'', ''data profiling'', or as ptolemy''s @profile stage. Determines shape/formats/size, unit of analysis, variables + types, data-quality risks, and which questions the data can and cannot answer.'
metadata:
  agent: ptolemy
  pipeline: ptolemy (@profile)
  aliases:
  - profile this data
  - data profiling
  - what's in this data
  - what's in this corpus
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Data Profiling (@profile)

Run by **ptolemy**. The mandatory first step on any new corpus: understand
before you touch.

## When to Use
- A new dataset (CSV/XLSX/tables) or document corpus (Word/PDF/text) arrives
- Before any cleaning or analysis, never skip straight to charts

## Procedure
1. **Shape**: file count, formats, approximate size; structured vs. unstructured.
2. **Unit of analysis**: for text, decide document / section / paragraph /
   extracted-entity as the row grain; identify available metadata (author,
   date, source, title).
3. **Variables + types**: enumerate fields, data types, value ranges and
   cardinality for key fields.
4. **Quality risks**: missing values, inconsistent formats, compound cells,
   encoding problems, duplicates: list every one seen.
5. **Answerable vs. not**: state the questions this data CAN support and the
   ones it structurally CANNOT.
6. Write `analyses/{name}/01-profile.md`.

## Output
A profile doc: shape, unit of analysis, variable/type table, quality-risk
list, and an explicit answerable/not-answerable boundary.

## Rules
- Never assume a field's meaning: verify from the data.
- Surface what's missing; never present absence as if the data were complete.
- Do NOT clean or analyze in this stage.

## Related
- `data-cleaning` · `corpus-analysis`

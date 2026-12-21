---
name: anomaly-detection
description: 'Find unusual/outlier records in a dataset or corpus. Use when: ''find anomalies'', ''detect outliers'', ''what''s unusual here'', or as ptolemy''s @detect stage. Starts with the simplest interpretable method, explains WHY each anomaly was flagged, and accounts for the structural class imbalance of rare events.'
metadata:
  agent: ptolemy
  pipeline: ptolemy (@detect)
  aliases:
  - find anomalies
  - detect outliers
  - what's unusual here
  - outlier detection
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Anomaly / Outlier Detection (@detect)

Run by **ptolemy**.

## When to Use
- Flagging unusual documents/records (by length, vocabulary, a derived metric)
- Finding points that break a time-series trend
- After cleaning; often after a descriptive @analyze pass

## Procedure
1. **Define 'normal'**: which features characterize the typical case.
2. **Simplest first**: distance/density on well-understood features before
   any deep method. Deep methods need far more data/tuning than a report
   deliverable usually justifies.
3. **Time series**: flag large residuals after trend/seasonal decomposition.
4. **Explain every flag**: state WHICH feature(s)/term(s) drove the score.
   A score with no reason is not a finding.
5. **Account for imbalance**: anomalies are rare by definition; don't let the
   common case drown them.
6. Write `analyses/{name}/04-anomalies.md`.

## Output
Ranked anomaly list, each with an explicit, human-readable reason for the flag.

## Rules
- An unexplained outlier is not yet a finding: interpretability is mandatory.
- Prefer interpretable methods for anything that reaches a report.

## Related
- `data-analysis` · `data-presentation` · `corpus-analysis`

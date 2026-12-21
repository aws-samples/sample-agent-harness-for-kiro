---
date: 2026-01-15
type: Attested Computation
pii: none
example: true
runtime: python3
executor: tools/example_metric.py
parameters:
  window_days: 7
attester: "re-run executor; result must match within 0.5"
result: 31.5
verified:
  - by: process:attester
    at: 2026-01-15T18:00:00Z
tags:
  - type/example
  - record/attested
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Attested computation: active hours, last 7 days

A number that appears in a report must be re-derivable. This card names the sanctioned executor,
its parameters and a deterministic attester. The report cites the card, not a hand-typed number.

- **Claim:** 31.5 active hours in the last 7 days.
- **Re-derive:** `python3 tools/example_metric.py --window-days 7`
- **Tolerance:** 0.5 hours (the attester fails outside it).

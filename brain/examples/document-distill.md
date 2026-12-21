---
date: 2026-01-15
type: document-distill
pii: none
example: true
source_doc: "Architecture overview v3.pdf"
distilled_by: hermes/claude
distilled_at: 2026-01-15T09:00:00Z
sensitivity: customer
tags:
  - type/example
  - record/document-distill
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Distill: Example Corp architecture overview v3

## In one paragraph
Event-driven order platform: an API layer writes orders to a queue; workers enrich and store them;
a nightly batch builds reports. The team wants agentic triage at the enrichment step.

## Facts (with page references)
- Orders arrive through one public API (p. 3).
- Enrichment workers run on containers, about 40 at peak (p. 5) `[UNVERIFIED]`.
- Reports are built nightly from a data warehouse (p. 7).

## Open questions for the customer
1. Who approves an agent's routing decision today?
2. What is the latency budget at the enrichment step?

---
date: 2026-11-10
type: learned
scope: observations
pii: none
tags:
  - type/learned
  - type/example
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Observations (human-written, pre-instinct)

Raw notes about something that went wrong or worked well, written in the moment. An observation
becomes an instinct only after it recurs or a human promotes it. Synthetic examples below.

| # | Date | Observation | Promote? |
|---|------|-------------|----------|
| 1 | 2026-01-10 | A draft reply referenced internal refactoring the recipient had never heard of | yes: "answer in the recipient's frame" |
| 2 | 2026-01-12 | A full test suite was run after every one-line edit; 20 minutes lost | yes: "targeted tests while building, full suite once per change set" |
| 3 | 2026-01-14 | A chat post went to the wrong thread because the thread parameter name was wrong | watch: confirm parameter names against the tool schema |

To promote: write the rule into a pending candidate (see `schemas/pending.schema.json`) or add it
by hand to the right section of `global.md`, then delete the row here.

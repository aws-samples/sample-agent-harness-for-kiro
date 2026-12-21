---
date: 2026-01-15
type: session-digest
pii: none
example: true
session_id: "example-0001"
source: process:session-ingest
generated: true
turns: 14
tags:
  - type/example
  - record/session-digest
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Session digest: example-0001

## User prompts (abridged)
1. "Pick up the backlog item about the date linter and run the gates."
2. "Why did the hook test fail on the second run?"
3. "Ship it, then write the session summary."

## Key decisions (auto-extracted)
- Keep the date linter warn-only for ambiguous weekday/date pairs; block only on a confirmed mismatch.
- Fix the flaky hook test by giving it a private temp dir instead of retrying it.

## Tools used
| # | Tool | Calls | Errors |
|---|------|-------|--------|
| 1 | shell | 22 | 1 |
| 2 | read_file | 31 | 0 |
| 3 | str_replace | 9 | 0 |

## Pointers
- Session summary: [[session-summary]]

---
date: 2026-01-15
type: ground-truth
pii: none
example: true
repo: example-corp/order-service
commit: "<pinned commit>"
tags:
  - type/example
  - record/ground-truth
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Ground truth from code: how order retries really work

Rule: the code wins over the wiki. Every claim cites `file:line` at a pinned commit.

| # | Claim | Evidence |
|---|-------|----------|
| 1 | Retries are capped at 3 | `src/worker/retry.py:42` (`MAX_RETRIES = 3`) |
| 2 | Backoff is exponential with jitter | `src/worker/retry.py:57-63` |
| 3 | Failed orders go to a dead-letter queue | `infra/queues.ts:18` |

[CORRECTION] The team wiki says retries are capped at 5; the code says 3 (`retry.py:42`).
Raise the discrepancy with the team; do not "fix" either side silently.

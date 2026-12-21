---
date: 2026-01-15
type: pulse
pii: none
example: true
generated: true
source: process:brain-sync
last_synced: 2026-01-15T07:00:00Z
freshness: CURRENT
tags:
  - type/example
  - type/pulse
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Source health

Written by the brain sync at `brain/knowledgebases/source-health.md`. The session-start hook reads
`last_synced:` above to warn when the brain is old; the session-start checklist and the stop hook
list every row marked stale or failed.

| # | Source | Status | Items | Last success | Note |
|---|--------|--------|-------|--------------|------|
| 1 | mail-calendar | OK | 16 | 2026-01-15T07:00:00Z | 2 events, 14 messages |
| 2 | chat | STALE | 31 | 2026-01-15T01:00:00Z | last success 6 h ago; the task list may undercount |
| 3 | ticketing | SKIPPED | 0 | 2026-01-14T07:00:00Z | connector not configured |
| 4 | docs-store | SUSPICIOUS | 0 | 2026-01-15T07:00:00Z | returned 0 changes on a weekday; check the connector |

Status values, one per row: ok, stale, suspicious, failed, skipped (written in capitals in the
table). Keep the words in capitals only in the Status column: the hooks match the capitalised
words anywhere on a line.

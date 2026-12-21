---
name: backlog-refresh
description: 'Refresh the backlog from every source. Use when: ''BR'', ''backlog refresh'', ''sync backlog'', ''what''s in the backlog''. Pulls from the brain backlog note, the inbox, the tracker and the task list, dedupes, ranks and presents.'
metadata:
  agent: hephaestus
  pipeline: hephaestus
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# BR: Backlog Refresh

Builds one ranked list of open work from the backlog note in `brain/projects/`, the brain inbox,
your tracker and your task list. It merges duplicates, flags stale items, checks git before it
calls anything done, and shows the result as a quadrant table with a counts line. Changes to the
tracker or task list stay drafts until you approve them.

Use it before a backlog bash session, at the start of a week, or when someone asks what is in the
backlog.

Follow `references/backlog-refresh.md` step by step.

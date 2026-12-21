---
date: 2026-03-11
type: workflow
acronym: WP
tags:
- type/workflow
- status/active
agents:
  primary: zeus
  pipeline:
  - zeus
pii: none
tier: daily-ops
needs:
- ticketing
- mail-calendar
description: 'Monday planning: week ahead, task review, goals.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Weekly Planning (WP) -- Monday Morning

## Trigger
Manual or the scheduler daemon (Monday 09:00)

## Steps
1. **Review calendar** -- Check mail/calendar for this week's meetings
2. **Review pending actions** -- Check last week's meeting notes for open action items
3. **Check tasks** -- Review in-progress and overdue tasks in the task list (brain/knowledgebases/task-radar.md). 
4. **Check chat** -- Scan key channels for anything needing attention
5. **Goal focus** -- Open your own goals file. Pick ONE goal to move this
   week: the one with the nearest KR due date, else the one with the least recent evidence. At least
6. **Draft priorities** -- Write top 3-5 priorities for the week
7. **Project pruning (PARA, Forte Labs)** -- Review project-radar.md. For each stale (🔴) or amber (🟡) project: decide to reactivate, defer, or archive. Move archived projects to cold-storage. Target: ≤15 active projects.
8. **Post to chat** -- Share priorities in team channel (optional)

## Inputs
- Last week's report: `reports/weekly/YYYY-WXX.md`
- Meeting notes from last week: `meeting-notes/`
- The task tracker tasks (via MCP)
- Calendar events (when mail MCP available)

## Output
- Updated priorities in current week's report draft

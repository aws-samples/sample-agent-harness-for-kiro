---
name: morning-briefing
description: 'Start of session briefing. Use when: ''SOS'', ''good morning'', ''start session'', ''where were we''. Picks up the last handoff, checks sources, reads today''s calendar and new asks, and presents the task quadrant.'
metadata:
  agent: zeus
  pipeline: zeus
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# SOS: Start of Session

Opens a work session. It finds where the last session stopped, checks which tools are
reachable, reads today's calendar and the asks that came in since, and sorts open tasks into a
quadrant with stable IDs (A, P, D, X). It is read only: any reply it suggests is a draft that
waits for your "send it".

Use it first thing in the day, or when you come back to a project after a break.

Follow references/morning-briefing.md step by step.

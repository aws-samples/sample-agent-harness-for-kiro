---
name: sync-brain
description: 'Refresh the brain''s pulse notes from your connected sources. Use when: ''SB'', ''sync brain'', ''refresh pulses''. Reads calendar, mail, chat, tasks and docs through the MCP role connectors, writes one pulse note per source and a source-health note, and flags a source that came back empty when it should not have.'
metadata:
  agent: zeus
  pipeline: zeus
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# SB: Sync Brain

Takes a read-only snapshot of each connected source (calendar, mail, chat, tracker and task
list, docs store) and writes it as a pulse note in `brain/knowledgebases/`, with frontmatter and
a `pii` label set by content. It also writes a source-health table, so a failed or suspiciously
empty source is visible instead of silent.

Use it at the start of a session, before a briefing, or when pulses look stale.

Follow `references/sync-brain.md` step by step.

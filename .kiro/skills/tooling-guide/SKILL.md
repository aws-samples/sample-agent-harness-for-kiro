---
name: tooling-guide
description: 'Reference for choosing tools and connectors: which MCP to use for which question, an optional local MCP host (one proxy per server, health, refresh), mail HTML rendering fixes, and which tools send immediately vs save a draft. Use when: choosing which tool/MCP to use, MCP host health, tool-selection strategy, or ''which tool should I use for X''.'
metadata:
  agent: zeus
  pipeline: zeus
  pii: none
  connectors: [chat, mail-calendar, tasks, docs-store, enterprise-search]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Tooling guide (on demand)

Loaded on demand, not resident, to keep per-turn context small.

## Execution
Read `references/tooling-guide.md` for the tool-selection table, the send-vs-draft matrix and
the optional MCP host notes.

---
date: 2026-01-15
type: readme
pii: none
example: true
tags:
  - type/example
  - scope/brain
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Example pulses

Pulses are generated snapshots of a live source, rewritten on every sync and read at session start.
A real sync writes them to `brain/knowledgebases/`. Real pulses that list people are `pii: low` and
stay local (the installer adds them to `.gitignore`); these examples are synthetic.

| # | Pulse | Source | Read by |
|---|-------|--------|---------|
| 1 | `calendar-pulse.md` | calendar connector | start-of-session (SOS) and quick-refresh (QR) prompts |
| 2 | `mail-pulse.md` | mail connector | SOS, QR, task verify |
| 3 | `chat-pulse.md` | chat connector | SOS, QR, task verify |
| 4 | `task-radar.md` | task lists + backlog | SOS, QR, weekly planning, monthly report |
| 5 | `docs-pulse.md` | docs-store connector (document library changes) | the brain sync's summary; any workflow that needs recent document changes |
| 6 | `source-health.md` | the sync itself: one row per source, plus `last_synced:` | hooks: session start, session-start checklist, source-health stop |
| 7 | `brain-health.md` | optional self-audit of the brain (frontmatter, links, staleness) | you, on demand; no hook reads it |

---
date: 2026-04-07
type: kiro-prompt
acronym: QRL
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Quick Radar Lite (QRL)

**Aliases**: harness lite, quick radar, just the quadrant, task view

**Trigger**: `@qrl` or say any alias above.

Ultra-lightweight session start. NO brain sync, NO MCP probes, NO credential checks.
Reads only cached/local data to present the Eisenhower quadrant as fast as possible.

```
Quick radar: read cached brain, present quadrant:

1. Read last session snapshot:
   - sessions/ dir (most recent JSON) OR tmp/last-eos.json
   - Show: when, last commit, open items (1-line each)

2. Read cached pulses (local files only, NO API calls):
   - knowledgebases/task-radar.md
   - brain/knowledgebases/task-radar.md
   - knowledgebases/stickies-pulse.md
   - knowledgebases/chat-pulse.md (action items table only)
   - brain/knowledgebases/calendar-pulse.md

3. Read git state:
   - git log --oneline -5
   - git status --short
   - ls inbox/ (if exists)

4. Assemble Eisenhower quadrant from cached data:
   - Merge the task list tasks + the task tracker tasks + chat action items + inbox items
   - Use due dates and importance flags for quadrant placement
   - Assign A#/P#/D#/X# reference IDs
   - End with: 🔴 A=N  🔵 P=N  🟡 D=N  ⚪ X=N  -- Total: N

5. Show today's calendar (from cached pulse, no API call)
   Attendees: quote attendee names exactly as the pulse gives them. Never fill in first names, roles or companies from a surname, and never move people between meetings. `(ext)` = external. `(attendees unavailable)` / `(cached HH:MM)` mean the lookup did not finish: say so rather than guess.

Present compactly. No health table. No sync. Just the radar.
If pulses are stale (>24h), note it: "⚠️ Pulses are N hours old. Run SOS or QR to refresh."
```

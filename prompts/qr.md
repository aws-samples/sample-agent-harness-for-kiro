---
date: 2026-04-22
type: kiro-prompt
acronym: QR
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Quick Refresh (QR)

**Aliases**: quick refresh, refresh tasks, mid-day sync, task check

**Trigger**: `@qr` or say any alias above.

Lightweight mid-session task refresh for the **current project**. Pulls local state,
cross-references for completions, re-renders the Eisenhower quadrant. No heavy syncs.
Project-specific extensions (e.g. the harness brain sync, email/chat scans) belong in that
project's `workflows/` directory.

```
Quick refresh for {project}: check task state:

--- LOCAL STATE ---
1. Read last session snapshot (docs/session-summary-*.md or sessions/ dir)
2. git log --oneline --since="6 hours ago" (recent work)
3. git status --short (uncommitted changes)
4. Check inbox/ for new items since session start

--- TASK SOURCES ---
5. Read docs/backlog.md or projects/backlog.md (if exists): open items
6. Read docs/roadmap.md (if exists): milestone status
7. Check for TODO/FIXME in recent commits: git diff HEAD~3 | grep -i 'todo\|fixme'

--- COMPLETION DETECTION ---
8. Cross-reference recent git commits against open tasks:
   - Commit messages mentioning task IDs or keywords = completion evidence
   - Mark items with evidence as completion candidates

--- PRESENT ---
9. Eisenhower quadrant from local sources:
   - Merge: backlog items + inbox items + git TODOs + session open items
   - Mark completion candidates with evidence source
   - Assign A#/P#/D#/X# reference IDs
   - End with: 🔴 A=N  🔵 P=N  🟡 D=N  ⚪ X=N  -- Total: N

10. Completion proposals (if any):
    - Items with git evidence: propose closing
    - Present as table for human approval
```

---

## Harness Context Overlay (for non-harness projects)

When running QR in a project OTHER than harness, and the harness brain vault exists at
`{vault}`, inject filtered context from cached pulse
files. This gives mid-day awareness without a full harness QR.

**When to activate**: CWD is NOT the harness vault, but the harness pulse files exist.
**When to skip**: CWD IS the harness vault (full harness QR handles everything), or pulse files don't exist.

### Step 1: Detect project context
```bash
python3 {vault}/utils/project_context_filter.py "$(basename $(pwd))"
```
Returns: `project_name`, `keywords`, `channels`, `contacts`, `todo_list`.

### Step 2: Read and filter the harness pulse files (cached, no API calls)
- `brain/knowledgebases/calendar-pulse.md`: meetings matching project keywords (next 3h)
  Attendees: quote attendee names exactly as the pulse gives them. Never fill in first names, roles or companies from a surname, and never move people between meetings. `(ext)` = external. `(attendees unavailable)` / `(cached HH:MM)` mean the lookup did not finish: say so rather than guess.
- `knowledgebases/chat-pulse.md`: action items matching project channels/keywords
- `brain/knowledgebases/mail-pulse.md`: emails matching project contacts/keywords
- `brain/knowledgebases/task-radar.md`: the task list items in the project's list

### Step 3: Present as "the harness Context"
After the project-local quadrant, add:
```
## 🧠 Harness Context (filtered for {project_name})

### Upcoming Meetings (next 3h)
- {filtered calendar items, or "None"}

### chat Activity
- {filtered action items, or "No project-related activity"}

### Cross-Project the task list
- {filtered the task list items from the project's list}
```

### Step 4: Merge urgent items into quadrant
Any urgent action items from the harness context should be added to the project quadrant
with source = "chat", "Email", or "Calendar".

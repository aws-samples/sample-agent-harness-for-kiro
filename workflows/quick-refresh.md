---
date: 2026-04-22
type: workflow
acronym: QR
aliases:
- quick refresh
- refresh tasks
tags:
- type/workflow
- status/active
agents:
  primary: zeus
  pipeline:
  - zeus
pii: none
tier: session
needs:
- mail-calendar
- chat
- ticketing
description: 'Mid-day refresh: light scan of mail, chat and the tracker for new asks, then an updated task list.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Quick Refresh (QR)

## Trigger
"QR", "quick refresh" or "refresh tasks".

A light check-in for the middle of the day. zeus (orchestrator) looks only at what changed since
the morning briefing or the last refresh, and updates the task list. Target time: under three
minutes. Use it after lunch, after a long meeting block, or before you decide what to work on
next.

## Rules for the whole run
- Create a TODO list with every step below. Mark each step done as you finish it, or N/A with the reason. The TODO list is the proof the workflow ran.
- Read only, except for the scratch file `tmp/proposed-tasks.md` (step 5). Suggested replies
  are drafts shown in chat. Nothing is sent until the user says "send it".
- Keep the IDs from this session's quadrant. If A2 was "review the draft" this morning, it is
  still A2 now.

## Steps

### 1. Set the window
The window starts at the first of these that exists:
1. The time of the last quick refresh in this session.
2. The modification time of `tmp/briefing.md`, which `morning-briefing` writes in its last
   step: `stat -f %m tmp/briefing.md` on macOS, `stat -c %Y tmp/briefing.md` on Linux.
3. Today 00:00.

If this session has no quadrant yet (no briefing ran), run step 8 of `morning-briefing` first
to build one, then continue. Everything below looks only at the window.

### 2. Next three hours
Check the mail-calendar connector for events in the next three hours. Always read this live,
since a morning copy misses moved and new meetings. Flag anything starting within 30 minutes and
any meeting with no prep notes.

### 3. New asks
1. Check the mail-calendar connector for new mail in the window. Keep messages that ask you for
   something, change a date or answer a question you asked.
2. Check the chat connector for direct messages, mentions and replies in threads you started.
3. Check the ticketing connector for items assigned to you or updated in the window.

For each ask, look for your own reply after it (sent mail, the chat thread). If you already
answered, drop it. A connector that errors is FAILED for this run, and one that is not set up is
SKIPPED.

### 4. What you finished
Look for evidence that open tasks are done:

```bash
git log --oneline --since="<window start>"
```

Add mail you sent, chat replies you posted and tickets you closed in the window. Match each
piece of evidence to a task in the quadrant. If a commit or reply clearly closes a task, show it
as "possibly done: <evidence>". Do not close anything yourself.

### 5. New commitments
Scan your own sent mail and chat replies in the window for promises ("I'll send it tomorrow",
"let me check"). Each one that has no task yet becomes a proposed task with a due date. Write
the proposals to `tmp/proposed-tasks.md` and run
`python3 utils/date_linter.py < tmp/proposed-tasks.md` before you show them. Create a task only
after the user says "do it".

### 6. Update the quadrant
Merge steps 3 to 5 into the session's quadrant:
- New asks go into A (act now), P (plan), D (quick or delegate) or X (defer), with the next
  free ID in that group.
- Tasks with done evidence stay listed with "possibly done" until the user confirms.
- Overdue tasks get ⚠ and tasks due today get 📌.

Show only what changed, then the counts:

| # | ID | Change | Task | Due | Source |
|---|----|--------|------|-----|--------|
| 1 | A3 | new | Answer the question on the test plan | today | chat |
| 2 | P1 | possibly done | Update the runbook | none | commit abc1234 |

`A=n P=n D=n X=n, total n`

If a source is FAILED or SKIPPED, say which one and that its items may be missing.

### 7. Verify
1. Every TODO item is done or N/A with a reason.
2. The date linter exited 0 on the proposed tasks.
3. Every FAILED or SKIPPED source is named in the output.
4. Nothing was sent, posted or closed.

## Output
The change table and counts in chat. The only file written is the scratch
`tmp/proposed-tasks.md`.

## Related
`morning-briefing` builds the quadrant this refresh updates and writes `tmp/briefing.md`.
`end-of-session` writes the session note the next briefing reads.

---
date: 2026-04-13
type: workflow
acronym: SOS
aliases:
- good morning
- start session
- where were we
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
- docs-store
description: 'Start of session: pick up where the last session stopped, check sources, read today''s calendar and new asks, present the task quadrant.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Start of Session / Morning Briefing (SOS)

## Trigger
"SOS", "good morning", "start session" or "where were we". The `session-start-checklist` hook
fires on these phrases and injects any sources it sees marked STALE or FAILED.

Run this at the start of a work session. zeus (orchestrator) answers three questions: where did
I stop, what is on today, and what should I do first. Target time: about five minutes. If a
source is slow or down, skip it, say so, and keep going.

## Rules for the whole run
- Create a TODO list with every step below. Mark each step done as you finish it, or N/A with the reason. The TODO list is the proof the workflow ran.
- Read only, with two exceptions: renaming the start prompt (step 2) and saving
  `tmp/briefing.md` (step 11). Any reply, post or invite it suggests is a draft shown in chat. It
  goes out only after the user says "send it".
- Every fact you present names its source and its freshness band (CURRENT, RECENT or STALE, as
  defined in `sync-brain`).
- Every weekday next to a date passes the date linter (step 11).

## Steps

### 1. Scope check
If you are in a project folder rather than the harness home, run steps 2, 3, 8 and 9 for that
project only and keep just the calendar and task items that mention it. Otherwise run
everything.

### 2. Resume the last session
Look for what the last session left behind, newest first:
1. `tmp/start-prompt.md`, written by `end-of-session`. If it exists and is newer than the last
   session summary, show its "What I was doing" and "Next concrete step" sections and ask:
   "Resume from this now, or run the full briefing first?" Wait for the answer.
2. The newest note in `brain/reports/sessions/` (format: [[session-summary]]): when it ended,
   the last commit, what was done and what was left open.
3. `tmp/session-recovery.json` from the `session-persist` Stop hook: branch, dirty files, last
   commits.

After the user picks a path, rename the start prompt to `tmp/start-prompt-consumed-<date>.md`
so it does not come back tomorrow. On a first run none of these exist: say "no handoff found"
and continue.

### 3. Local state
Run one shell command for the basics:

```bash
git log --oneline -10; git status --short; ls brain/inbox/
```

Report uncommitted files (someone may be mid-edit, so leave them alone) and new inbox items. If
`brain/inbox/` is missing, create it and report "inbox empty". Notes with `type: deferred-task`
were parked for this session and go into the quadrant in step 8.

### 4. Source health
Read what the session-start hooks injected. `HARNESS_CRED_CHECK` is an optional environment
variable holding a command (for example a cloud CLI's "who am I" call) that the `session-start`
hook runs and reports as active or expired, once its program is listed in `config/operator-programs.txt` (ships empty; see `hooks/README.md`, "Configuration and
environment"). The hook also reports brain freshness from
`brain/knowledgebases/source-health.md`.

Then probe each connected source once with a cheap read:

| # | Role | Probe |
|---|------|-------|
| 1 | mail-calendar | list today's events |
| 2 | chat | read one channel you follow |
| 3 | ticketing | list your open items |
| 4 | docs-store | list recent changes in your main library |

A failed probe marks that source FAILED for the rest of the run. Do not retry it. A role with
no server configured is SKIPPED. If credentials are expired, show your refresh command (the
`<sso-refresh>` placeholder in `mcp/placeholder-map.md`, which you replace by hand with your own
command) and move on. The installer does not fill placeholders. To wire a role, edit its
placeholder in the agent JSONs that use it; find them with
`grep -l '<chat-mcp>' .kiro/agents/*.json` (swap in the role's placeholder).

If you ran `sync-brain`, read its pulse notes instead of calling each connector again, and
label what you take from them with their freshness band.

### 5. Today's calendar
Check the mail-calendar connector for today's events. For each one give the time in your zone,
title, attendees and whether you have prep notes in `brain/meeting-notes/`. Flag overlaps and
any meeting that starts within the hour. Add tomorrow morning so an early start does not
surprise you. If the calendar FAILED, say "calendar unavailable". An empty list would look like
a free day.

### 6. New asks
Check the mail-calendar connector for unread mail since the last session (at least 24 hours) and
the chat connector for direct messages and mentions. Keep items that ask you for something or
change a plan.

Before you call anything "needs a reply", look for your own answer: search sent mail and the
chat thread for a reply from you after the ask. If you already replied, drop it. A thread older
than seven days with no movement is shown as "stale, verify before acting".

List changes to documents you own or follow in the docs-store, one line each.

### 7. Learning queue
If the learning loop is on, run:

```bash
python3 -m learning.loop status
```

If `pending_candidates` is above zero, mention the count and that
`python3 -m learning.loop promote` lists them as a dry run. Approve nothing here. That is its
own step, covered in `learning-triage`. If the loop is off, mark this step N/A.

### 8. Task quadrant
Pull open tasks from the ticketing connector, plus the open items from step 2 and the deferred
tasks from step 3. Search the brain for context on any task you do not recognise:

```bash
python3 tools/brain_search.py "<task keywords>" --limit 3
```

Sort every task into one of four groups and give it a short ID that stays fixed for the whole
session, so the user can say "A2 is done":

| # | Group | ID | Goes here |
|---|-------|----|-----------|
| 1 | Act now | A1, A2 | overdue, due today, blocking someone |
| 2 | Plan | P1, P2 | important, due later this week or undated |
| 3 | Quick or delegate | D1, D2 | under 15 minutes, or someone else owns the next step |
| 4 | Defer | X1, X2 | no date, no recent activity, duplicates |

Check each open task for evidence it is already done (a commit, a sent mail, a closed
ticket). If you find some, show "possibly done: <evidence>" and let the user decide. Never
close or change a task yourself.

Each table row needs: #, ID, task, due date, source. Prefix overdue tasks with ⚠ and tasks
due today with 📌. End with the counts: `A=n P=n D=n X=n, total n`.

### 9. Present the briefing
Keep it short, in this order:
1. Handoff: where you stopped and the next step.
2. Today: the meetings from step 5.
3. Needs a response: the asks from step 6, each with a next action.
4. Source health: OK, STALE, SUSPICIOUS, FAILED or SKIPPED per source, with the time checked.
5. The quadrant from step 8.
6. Top three: what to do first, one line each on why.

If a reply would help, write it as a draft under the item and ask "send it?" Nothing goes
out until the user says so.

### 10. Calendar reminders
Add a one-line reminder where one applies. Start the workflow only if the user asks.

| # | When | Reminder |
|---|------|----------|
| 1 | Monday | weekly planning (`weekly-planning`) |
| 2 | Last week of the month | monthly report inputs, if your team writes one |

### 11. Verify
Save the briefing text to `tmp/briefing.md` (scratch, gitignored; create `tmp/` if missing).
`quick-refresh` uses this file's time as its window start. Then check:
1. Every TODO item is done or N/A with a reason.
2. `python3 utils/date_linter.py < tmp/briefing.md` exits 0. Exit 2 means a weekday does not
   match its date: fix it and run it again.
3. No STALE, SUSPICIOUS or FAILED source is presented as current.
4. Nothing was sent, posted, booked or closed.

## Output
The briefing in chat. Nothing is written to the brain. The only files touched are the renamed
start prompt and `tmp/briefing.md`.

## Related
`end-of-session` closes the session this one opens. `quick-refresh` repeats steps 5, 6
and 8 at mid-day.

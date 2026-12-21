---
date: 2026-04-15
type: workflow
acronym: BR
aliases:
- backlog refresh
- sync backlog
- what's in the backlog
tags:
- type/workflow
- status/active
agents:
  primary: hephaestus
  pipeline:
  - hephaestus
pii: none
tier: build
needs:
- ticketing
- mail-calendar
description: Pull the backlog from notes, inbox, tracker and task list, dedupe, rank and present it.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Backlog Refresh (BR)

## Trigger
"BR", "backlog refresh", "sync backlog", "what's in the backlog".

hephaestus (task manager) gathers every open work item into one list, removes duplicates, ranks
what is left and shows it to the user. Run it before a `backlog-bash` session, at the start of
the week, or when the backlog feels out of date.

## Rules for the whole run
- Create a TODO list with every step below. Mark each step done as you finish it, or N/A with the reason. The TODO list is the proof the workflow ran.
- Drop nothing yourself. Stale items, merges and closures are proposals.
- Edits to the backlog file wait for "do it". Changes in the ticketing connector or a shared
  task list are shown as drafts and also wait for "do it". Any message to a person waits for
  "send it".
- Commit only if the user asks, staging only the backlog file.

## Steps

1. **Read the backlog file.** Open `brain/projects/backlog.md`. If the folder or file is
   missing, create it with frontmatter (`date`, `type: backlog`, `pii: none`, `tags`) and an
   empty table with these columns: ID, Title, Status, Priority (P0-P3), Effort (S/M/L), Due
   (date or blank), Depends on, Last touched. On a first run the table is empty and steps 2
   and 3 fill it.
2. **Read the inbox.** List `brain/inbox/` (skip `brain/inbox/archive/`). For each item,
   decide: new backlog item, update to an existing item, or information only. Items follow
   [[inbox-note-standard]].
3. **Read the task lists.** If the `ticketing` connector is enabled, list open issues assigned
   to the user. If the `mail-calendar` connector has a task list, read it too, since some items
   live only there. If neither is available, mark this step SKIPPED.
4. **Check git for finished work.** Run `git log --oneline -50` and look for backlog IDs in
   commit messages. Such a commit is a hint. Treat an item as done only when the commit exists
   and the files it promised are there.
5. **Merge and dedupe.** Build one list from steps 1 to 4. Two entries are duplicates when they
   share an ID, or when they describe the same work under different titles. Keep the fuller
   entry and note the merge. Show a short table of every merge you made.
6. **Flag stale items.** An item with no activity for 30 days and no clear next step is stale.
   Propose close, defer or keep for each one.
7. **Rank.** Score each open item:
   `priority x 100 + 30 if status is in progress + 20 if unblocked - effort penalty - staleness penalty`.
   Priority: P0=4, P1=3, P2=2, P3=1. Effort penalty: S=0, M=10, L=20. Staleness penalty (days
   since last touched): 0 for 0-6, 5 for 7-13, 10 for 14-29, 20 for 30 or more.
8. **Present.** Show one table grouped by quadrant, with a numbered first column:
   `# | ID | Title | Priority | Effort | Due | Score | Source | Status`. Quadrants: A (act
   now: P0, due within 7 days, or blocking other work), P (plan: P1, or P2 with a plan ready), D
   (delegate or quick: someone else owns the next step), X (defer: P3, stale, blocked). End
   with `A=N P=N D=N X=N, total N` and name the top unblocked item as the next one to work.
9. **Propose changes.** List each change: new rows, status updates, merges, closures,
   inbox items to archive. Edit `brain/projects/backlog.md` and move processed inbox items to
   `brain/inbox/archive/` (create it if missing) only after the user says "do it". Connector
   changes follow the same rule.
10. **Verify.**
    1. Every TODO item is done or N/A with a reason.
    2. Re-read the backlog file: every ID in your table appears in it once.
    3. The counts line matches the rows.
    4. No row claims done without evidence from step 4.
    5. Nothing changed in a connector without "do it".

## Output
- The ranked backlog table and counts line in chat
- `brain/projects/backlog.md` updated after approval
- A list of proposed ticketing and task-list changes, not yet applied

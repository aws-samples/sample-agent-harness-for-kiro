---
date: 2026-03-12
type: workflow
acronym: SB
aliases:
- sync brain
- refresh pulses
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
description: Refresh pulse notes from each connected source and flag a source that returned empty instead of failing.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Sync Brain (SB)

## Trigger
"SB", "sync brain" or "refresh pulses". Run it at the start of `morning-briefing` or whenever
the user asks. zeus (orchestrator) pulls a fresh snapshot from each connected source and writes
it to the brain as a "pulse" note. Other workflows read the pulses instead of calling every
source again.

## Rules for the whole run
- Create a TODO list with every step below. Mark each step done as you finish it, or N/A with the reason. The TODO list is the proof the workflow ran.
- Read only, except that it writes the pulse notes and `source-health.md`. It never sends,
  books or deletes anything.
- A failed source never blocks the others.
- Pulses are rebuilt each run. Never hand-edit them or write into curated notes.
- Check a pulse fact live before it goes into anything that leaves the machine.

## Statuses and freshness
Each source gets one status: OK, STALE, SUSPICIOUS, FAILED or SKIPPED. The hooks match STALE and
FAILED, so use these words exactly. Freshness bands, used by every workflow that reads a pulse:

| # | Band | Age of the data |
|---|------|-----------------|
| 1 | CURRENT | under 4 hours |
| 2 | RECENT | under 24 hours |
| 3 | STALE | 24 hours or more |

## Where pulses go
Six notes in `brain/knowledgebases/` (the workflow creates the folder if it is missing):
`calendar-pulse`, `mail-pulse`, `chat-pulse`, `task-radar`, `docs-pulse` and `source-health`,
each a `.md` file. The first five start from `brain/templates/pulse.md`. See
`brain/examples/pulses/` for filled-in samples.

Frontmatter on every pulse:

```yaml
---
date: 2026-01-15
type: pulse
pii: low            # a pulse that lists people is low, none only if it holds no names
generated: true
source: <connector role>
synced_at: 2026-01-15T07:00:00Z
freshness: CURRENT
item_count: 12
tags:
  - type/pulse
---
```

Label `pii` by content, per [[frontmatter-contract]]. A `pii: low` pulse stays out of git and out
of `tools/brain_search.py` results.

## Steps

1. **Check connectors.** For each role (`mail-calendar`, `chat`, `ticketing`, `docs-store`), make
   one cheap read call. A call that errors marks the source FAILED. A role with no server
   configured is SKIPPED. Continue with the rest either way. On a fresh clone with no connectors
   set up, every role is SKIPPED; that is expected.
2. **Read the last counts.** For each source, read `item_count` from its current pulse, if one
   exists. You need it for step 8. On a first run there is none, so step 8 cannot fire.
3. **Calendar.** With the `mail-calendar` connector, list today's and tomorrow's events: time,
   title, organizer role, and a matching `brain/projects/` card.
4. **Mail.** List messages since the last `synced_at` (or the last 24 hours): unread count,
   flagged items, and messages that ask the user for something.
5. **Chat.** With the `chat` connector, list recent mentions of the user and new direct
   messages. Resolve each sender with the connector's user lookup, never from a handle. Read the
   whole thread before you mark it "needs reply": the user may have answered already.
6. **Tasks.** Read open items from the `ticketing` connector, and from the task list in
   `mail-calendar` if it has one: counts, overdue items, items due today.
7. **Docs.** With the `docs-store` connector, list documents changed since the last sync, with
   path and link.
8. **Flag suspicious empties.** If a source returns 0 items but its previous pulse had more
   than 0, mark it SUSPICIOUS. That usually means expired credentials, not an empty inbox. A
   SUSPICIOUS source keeps its old pulse untouched. Record it in `source-health.md` (step 10)
   and skip it in step 9.
9. **Write the pulses.** For every source that is OK, overwrite its pulse whole. Skip FAILED,
   SKIPPED and SUSPICIOUS sources: their old pulse, if any, stays as it was. Set `freshness`
   from the bands above.
10. **Write source health.** Write `brain/knowledgebases/source-health.md` with `last_synced:`
    (ISO 8601 time) in its frontmatter, next to `date`, `type`, `pii: none` and `tags`. Add one
    row per source:
    `# | Source | Status | Items | Last success | Note`. The session-start and stop hooks read
    this file.
11. **Verify.** Print one line, for example
    `Brain synced: 4/5 pulses OK, 1 SKIPPED (docs-store not configured)`, then the health table.
    Then check:
    1. Each pulse you wrote has `date`, `type`, `pii`, `tags` and `synced_at`, and its
       `item_count` matches the rows.
    2. Every SUSPICIOUS source's pulse is unchanged.
    3. `source-health.md` has `last_synced:` and one row per source.
    4. The summary line's counts match the health table.

## Output
Rewritten pulse notes in `brain/knowledgebases/` for every OK source, a fresh
`source-health.md`, and the summary line plus health table in chat. Nothing leaves the machine.

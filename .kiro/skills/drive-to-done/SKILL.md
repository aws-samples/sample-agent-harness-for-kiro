---
name: drive-to-done
description: 'Carry every request that outlasts the current turn to one truthful final state: DONE (with proof), PARKED (with why, the next step and a date), or BLOCKED (with a single decision card for the person). Use when: ''build'', ''fix'', ''ship'', ''draft'', ''set up'' something that will take more than this turn, when asked ''where are we'', ''what remains'', ''done?'', when about to stop with work unfinished, or after a compaction or host move. Code that is built and passing tests is still not done.'
metadata:
  pipeline: capture -> done test -> do -> prove -> end state -> status on change
  aliases:
  - drive to done
  - finish it
  - where are we
  - what remains
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Drive to done

A task that outlives the turn needs an owner, a test for "finished", and one honest way to end. This
skill is the habit; `utils/ledger.py` holds the items and `utils/done_check.py` lists what a session
would abandon if it stopped now.

## 1. Capture
- One ledger item per ask that outlives the turn: `python3 utils/ledger.py open --title "<ask in the person's words>" --session <name>`.
- Put an EARS-style accept line in the title or body: "WHEN <trigger>, THE <thing> SHALL <one observable result>." That line is the done test.
- Reuse an open item when the new ask is the same ask. A small question you answer this turn needs no item.
- Say one line: `Captured: <id>`.

## 2. Done test
- Take the test from the kind of work (the work-type config, when one exists).
- With none, the test is "the person confirms". Say that out loud so nobody assumes more.

## 3. Do it, then prove it
- Evidence must match the test: an existing file, a commit you can reach, a named test run, a score file.
- A worker's "done" is a claim. Check the evidence yourself before you repeat it.
- Never close on text alone when a file or a commit exists to point at. Never lower a done test to make it pass.

## 4. End state (exactly one)
| End state | What you record |
|---|---|
| DONE | `ledger.py done ID --evidence <path-or-url>` |
| PARKED | `ledger.py park ID --reason R --resume-step S --until YYYY-MM-DD` |
| BLOCKED | `ledger.py ask ID --decision Q --rec R`: one table row, with your recommendation |

Code that is built and passing tests is still not done. A parked item whose date has passed is an offender again.

## 5. Status line
Post it only after a change or on request, as counts: `Open N | running N | waiting on you N | done N` (open, running, waiting on you, done).

## 6. Before you stop
Run `python3 utils/done_check.py --session <name>`. Each item it lists is done, parked, blocked, or work continues. The Stop hook prints the same list as advice and blocks only when `enforce` is true in `config/done_check.json`.

## 7. After a compaction or a host move
Read `ledger.py needs`. Before building on any earlier "done" claim, confirm it in git or the live system.

## 8. Never
- Create an item for work with no possible end ("always do X" is a standing order, not a task).
- Park without a date, or block without a recommendation.

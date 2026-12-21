---
date: 2026-12-07
type: workflow
acronym: WCS
aliases:
- week close
- week-close sweep
- close the week
- friday sweep
- shut everything down for the week
tags:
- type/workflow
- topic/week-close
- status/active
agents:
  primary: zeus
  pipeline:
  - zeus
pii: none
tier: session
needs: []
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Week-Close Sweep (WCS)

Skill: `.kiro/skills/week-close-sweep/SKILL.md`.

Prove the week is closed: every repo committed and pushed, the host not under pressure, nothing
reported as fine that was not checked. The sweep is read-only. Nothing is turned off without your yes.

## Steps

1. **Run the sweep.** `python3 utils/sweep.py`. To keep the output: `python3 utils/sweep.py | tee tmp/sweep-$(date +%F).txt`.
2. **Read every row with its evidence.** A NOT EXECUTED row is a blind spot, not a pass. Name the cause
   (not a git work tree, git missing, timeout) and fix it or say it stays unproven.
3. **Present the proposed actions** as a numbered list. Say what each command changes.
4. **Wait for a yes, action by action.** A broad "yes" covers only the first step. Never push a branch that is not yours,
   and never touch another session's dirty files.
5. **Apply.** Run each approved command by hand, or with `python3 utils/sweep.py --apply ID` for ids you listed under
   `apply` in `config/sweep.json` (terminal only).
6. **Re-run the sweep.** Success is VERDICT CLOSED, or CLOSED WITH WARNINGS with each WARN named and accepted.
   UNKNOWN is not success.
7. **Hand off.** Run the restart or end-of-session workflow (`workflows/end-of-session.md`).

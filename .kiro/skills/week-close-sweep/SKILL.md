---
name: week-close-sweep
description: 'End-of-week sweep that proves the week is closed: every configured repo committed and pushed to every remote, host pressure, and what could not be checked. Use when: ''week close'', ''week-close sweep'', ''close the week'', ''friday sweep'', ''shut everything down for the week''. One read-only table from utils/sweep.py; a check that could not run says NOT EXECUTED, never PASS; every turn-off action is proposed, never run without your yes.'
metadata:
  agent: zeus
  pii: none
  tags:
  - type/skill
  - topic/week-close
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Week-close sweep

One repeatable sweep for the end of the week. It prints one table
(`# | area | check | result | evidence | proposed action`) and a verdict.

## Run

```
python3 utils/sweep.py                      # read-only table
python3 utils/sweep.py --json               # same data, same exit code
python3 utils/sweep.py --only repos         # one area (repos, host)
python3 utils/sweep.py --repo ../other-repo # check a repo that is not in config/sweep.json
python3 utils/host_metrics.py --grade       # the host numbers on their own
```

Exit 0 closed, 1 a check FAILED, 3 nothing failed but a check did not run. The VERDICT line says CLOSED,
CLOSED WITH WARNINGS, NOT CLOSED or UNKNOWN.

## Rules

1. **NOT EXECUTED is never PASS.** A timeout, a missing binary, a repo that is not a git work tree, a git error
   or an unreadable answer is NOT EXECUTED. Say "I cannot prove it", never "fine", and name the cause.
2. **Read-only.** The sweep runs `git status`, `log`, `remote`, `stash list`, `for-each-ref` and `host_metrics.py`
   with no index lock and no prompts. Proposed actions are printed, never run.
3. **Apply is narrow.** `--apply ID` runs only ids listed under `apply` in `config/sweep.json` (empty by default),
   only on a real terminal, with a typed `yes` per action. It refuses in headless, cron or piped runs.
4. **Another session's dirty files** in a shared repo are reported, never touched (no stash, reset or commit).
5. **"On a remote" is as of the last fetch.** The sweep does not contact the remote. Run `git fetch` yourself first
   if you need the remote's current state.
6. The limits in `config/sweep.json` (`host_limits`) are example values. Set your own.

## Workflow

`workflows/week-close-sweep.md`.

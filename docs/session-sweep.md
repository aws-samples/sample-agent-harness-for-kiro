---
date: 2026-12-17
type: reference
pii: none
tags:
  - type/reference
  - topic/orchestration
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Session sweep: one pass over every agent session

`utils/session_sweep.py` reads every managed session (local tmux tabs and, if you list them, remote tmux hosts),
sorts each into a class and prints one report. By default it only reads. Config: `config/sweep-sessions.json`.
Tests: `tests/test_session_sweep.py`.

```bash
python3 utils/session_sweep.py table          # read-only table
python3 utils/session_sweep.py run            # report plus a nudge plan, nothing sent
python3 utils/session_sweep.py run --go       # send the plan, at most `cap` nudges
```

## Classes

In order: `not-checked`, `dead`, `blocked-on-human`, `stalled`, `working`, `status-stale`, `idle-with-open-work`,
`idle-done`. A host that cannot be listed adds a NOT CHECKED note and its sessions are absent, never assumed idle.
A session that times out is `not-checked`, counted and printed first. Unknown stays unknown.

## Drift

The sweep reports, and never fixes: a status that says done while ledger items stay open, open items with no status
file, and open items whose owner matches no live session (listed once, never nudged).

## Nudges

A nudge is one templated sentence made of fixed words and ledger ids. Pane text never enters it. There is no nudge, with the
reason printed, for a control session, the caller's own session, a retired one, one that is compacting, working, stalled,
blocked on a human, dead, parked with a date, not checked, or idle with nothing open. Sending uses the idle-verified path
(`utils/fleet.py`, then `utils/say.py`).

## Safety

Pane text is untrusted: it appears in the report, labelled, and nowhere else. Receipts hold the session name, the kind and
the result. Subprocess calls are list-form through `utils/argv_guard.py`. Exit 3 means at least one session or host was not
checked. See T122 and T123 in [THREAT-MODEL.md](THREAT-MODEL.md).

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

# Role pins: some roles stay home

Some sessions should never run on a remote box: the control session, anything that holds your credentials, anything that
drives a local app. A pin says so once, and the placement rules obey it before any other rule.

Tool: `utils/placement.py`. Config: `config/placement.json` (ships empty). Tests: `tests/test_placement_pins.py`.

```json
{"pinned_local": ["control", "mail"], "twins": {"mail": {"name_suffix": "-remote", "reason": "read-only digest"}}}
```

1. **Match.** The pin matches the leading token of the session name, case-insensitive, ignoring leading emoji and host
   markers. `control` and `control#2` match; `controller` does not.
2. **Verdict.** `placement.py verdict --role control` prints `local (pinned: control)`. A pin is checked before size and
   pressure.
3. **Move.** `placement.py move SESSION --to remote` refuses a pinned role with exit 2. `--force --reason TEXT` goes
   through and is logged with the caller.
4. **Twins.** `twins` names the only allowed remote copy of a role: the name must be the role plus `name_suffix`, with a
   stated reason.
5. **Digest.** `pin_violations()` returns one rule line for each pinned role found running remotely, ending with the command
   that moves it back. `utils/day_digest.py` prints those lines under "Needs you" for every `session` result it is given.

A malformed config means no pins plus a warning, so a typo never blocks a move silently.

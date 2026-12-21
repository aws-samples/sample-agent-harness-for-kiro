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

# Day tick extras: weekend override, nudge graduation, ledger source

`utils/day_tick.py` runs your start-of-day and end-of-day steps with no model calls and records a receipt for each. Three
additions sit on top of the base clock described in the README.

Tests: `tests/test_day_tick_deltas.py`, `tests/test_ledger_src.py`.

## Weekend override

With `weekdays_only` set, the clock does nothing on a Saturday or Sunday. `tick <phase> --ignore-weekend [--by WHO]` and
`status --ignore-weekend` bypass that one gate for that one call. The kill switch, the off-until file and the per-kind off
files still win. The digest names who bypassed it, and nothing is written to config.

## Nudges that graduate

`config/day_tick.json` maps a nudge kind to `off`, `shadow` or `live` under `nudges` (empty by default).

1. `day_tick.py nudge KIND TARGET "text"` writes a receipt holding a hash of the text, never the text. In `live` mode it also
   sends through the idle-verified say path. `nudge_daily_cap` (default 5) limits sends.
2. `day_tick.py graduation KIND` prints the evidence against `graduation` (`min_receipts` 20, `min_working_days` 10,
   `max_wrong_targets` 0) and says ready or not ready. It never edits config: you move a kind from `shadow` to `live` yourself.
3. `day_tick.py mark-wrong KIND RECEIPT-ID` records a wrong target, which counts against `max_wrong_targets`, so a kind with a wrong target is not ready.
4. A file named `off-KIND` in the digest directory beats the config at once.

## Ledger source

`config/ledger.json` has `default_src_from_env` (false by default) and `src_env` (`HARNESS_SESSION`). When on, a ledger item
opened without `--src` records the value of that variable as its source label (otherwise `cli`), so a later sweep can tell whose it is.

## Role pins in the digest

`utils/day_digest.py` passes every result of kind `session` (`name`, `host`, optional `reason`) to
`placement.pin_violations()` and lists any pinned role found running remotely under "Needs you". See [role-pins.md](role-pins.md).

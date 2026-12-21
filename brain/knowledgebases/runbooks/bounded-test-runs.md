---
date: 2026-11-03
type: reference
pii: none
tags:
  - type/reference
  - scope/testing
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Bounded test runs

How agent sessions run tests so a run can never hang the session. Pair this with a
`bounded-test-runs` skill and a `timeout = 300` setting (pytest-timeout) in `pyproject.toml`.

## Why these rules
- A per-test timeout and a wall-clock cap keep the session responsive: on a full suite of
  thousands of tests a stuck test ends the run with its name in the log, instead of holding the session
  until a human interrupts it.
- Targeted tests while building, and one full suite per merge request, mean you wait for the full
  suite once per change instead of after every edit.
- Private temp dirs let several agent sessions on one machine run tests at the same time without
  sharing state, so tests that check the temp dir stay stable.

## Rules
1. Per-test timeout (300 s), wall-clock cap (25 min), stdin closed: every run.
2. Over about 2 minutes: run in the background with a log and poll it; never block a tool call on it.
3. Targeted tests while building; one full suite per merge request, before push.
4. `--durations=15` on full runs; slow tests get an explicit marked timeout or a fake.
5. A timeout is a finding: name the test, fix it or file it. No blind re-runs.
6. Tests use private temp dirs; no global or cross-session state.

## Example command
```bash
timeout 1500 python3 -m pytest -q --timeout=300 --durations=15 tests/ < /dev/null > /tmp/test.log 2>&1 &
```
(On macOS install GNU coreutils for `timeout`, or rely on pytest-timeout plus the agent's own
shell timeout.)

## Follow-ups
- Hermetic guard: a conftest check that fails a test which opens a network socket or starts an
  external CLI without a fake.
- CI uses the same per-test timeout via `pyproject.toml`.

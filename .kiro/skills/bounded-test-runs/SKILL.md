---
name: bounded-test-runs
description: 'Run test suites so they can never hang an agent session. Use BEFORE running any full test suite or any command that may take more than a minute: ''run the tests'', ''full suite'', ''pytest'', ''VG gate 2/8'', ''CI parity'', ''mvn test''. Every run gets a per-test timeout, a wall-clock cap and closed stdin; long runs go to the background with a log you poll; full suites run once per MR, not after every edit. Bounded runs keep the session responsive: a stuck test times out with its name in the log.'
metadata:
  agent: zeus
  pipeline: pick targets -> bounded run (fg if <2 min, else --bg) -> poll --status -> on Timeout read the named test -> fix or mark
  aliases:
  - bounded tests
  - run tests safely
  - test hang
  - tests stuck
  - full suite
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# bounded-test-runs: tests never hang the session

## The rules (every test run, every repo)
1. **Three limits, always.**
   - Per test: `--timeout=300` (pytest-timeout). A hung test fails and its stack names it.
   - Whole run: `timeout 1500` (25 min) around the command. Exit 124 = cap hit, report it.
   - No prompts: stdin closed (`< /dev/null`).
2. **Over ~2 minutes = background + poll.** Start it detached, write to a log, return at
   once, check with a status call between other work. Never block a tool call for
   longer than its own timeout, and never `sleep` waiting for it in a loop of 20+ min.
3. **Targeted while building, full suite once per MR.** Run the touched tests (and their
   neighbours) after each edit; run the full suite once before push. CI covers the rest.
   The rule came from a session that reran the full suite after every small edit.
4. **Know your baseline.** `--durations=15` on every full run; a test that creeps above
   60 s gets a `@pytest.mark.timeout(N)` with a reason, or a fake.
5. **A hang is a finding.** When a run times out: name the test from the log, decide
   (missing fake for a network/CLI/model call, lock held by another session, real
   deadlock), fix it or file it. Never just re-run hoping it passes.
6. **Shared machine awareness.** Other agent sessions run tests and write the shared temp
   dir. Tests must use private temp dirs; a test that depends on global state is a flake.

## Example runner
A `scripts/run-tests.sh` wrapper can implement all of this (pyproject also sets `timeout = 300`):
```bash
scripts/run-tests.sh tests/test_x.py tests/test_y.py   # targeted, foreground, bounded
LOG=$(scripts/run-tests.sh --bg)                         # full suite, returns the log path
scripts/run-tests.sh --status "$LOG"                     # running (exit 3) or the result lines
```
Knobs: `RUN_TESTS_PER_TEST` (300), `RUN_TESTS_WALL` (1500), `RUN_TESTS_LOG_DIR`.

## Any other repo (pytest)
```bash
timeout 1500 python -m pytest <targets> -q -p no:cacheprovider --timeout=300 --durations=15 \
  < /dev/null > /tmp/<repo>-tests.log 2>&1 &
```
Without pytest-timeout installed, add it (`uv run --with "pytest-timeout==2.4.0"`, or the version you have tested) rather than drop
the per-test limit. Maven: `timeout 1800 mvn -B -o test -Dsurefire.timeout=600`.

## Related
- `brain/knowledgebases/runbooks/bounded-test-runs.md` (the why behind each rule)
- `.kiro/skills/verification-gate` (gates 2 and 8 run through this skill)

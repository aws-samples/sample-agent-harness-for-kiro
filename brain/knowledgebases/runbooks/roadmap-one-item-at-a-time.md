---
date: 2026-10-21
type: runbook
pii: none
tags:
  - type/runbook
  - scope/delivery
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Runbook: executing a roadmap one item at a time

How an agent works through a multi-item plan without drifting, faking progress or breaking
earlier work.

1. **One item at a time.** Finish, verify and commit an item before starting the next.
2. **Full verification gate between items:** built, tested, wired (a named real caller exists),
   committed, pushed. "Built and tested" alone is not done.
3. **Re-read the plan premise before each item.** If the premise turns out to be wrong (the
   feature already exists, the dependency does not behave as assumed), stop and re-scope honestly;
   report it instead of building around it.
4. **Never remove planned scope silently.** A reviewer may propose a cut; the user decides.
5. **Fresh eyes for review:** run the review in a separate agent or session from the one that
   built the item, so the builder does not grade its own work.
6. **Stage live code changes atomically:** write hook or classifier changes to a temp file, test
   them, then move them into place in one step, so a running session never sees a half-written file.
7. **End-of-run summary:** done items with their evidence, re-scoped items with the reason, and
   what was not checked.

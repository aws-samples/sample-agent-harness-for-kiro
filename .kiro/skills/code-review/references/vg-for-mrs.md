---
date: 2026-11-03
type: reference
pii: none
tags: [type/reference, topic/code-review, topic/verification-gate]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# The 10-gate VG ladder for an MR under review (owner rule: every MR, every issue build)

Same ladder as `workflows/verification-gate.md`, with the meaning each gate has when a REVIEWER
checks someone else's MR in a repo where agents never push and deploys are human-gated. The
reviewer always writes all 10 rows. The `VG local` scope (gates 1-7) does NOT apply here: gates that
cannot be reached are written as N/A with a reason, never omitted.

Status values: `PASS` (typed evidence token required), `FAIL`, `N/A` (reason names what is absent,
at least 8 words), `PENDING-POST-MERGE` (who verifies after merge).

| # | Gate | PASS evidence token (validator checks the type) | N/A allowed when |
|---|------|-------------------------------------------------|------------------|
| 1 | Built | build/import/synth command + exit 0 | nothing executable changed (docs only) |
| 2 | Tested | your own run: `N passed` (and `N failed`) | no code and no tests changed |
| 3 | Validated | acceptance criteria mapped met/not met; holdouts PASS for bot-built MRs | the MR closes no issue AND says why |
| 4 | Wired | `path:line` of a named caller for each new public symbol | cr_facts lists NO new public symbols |
| 5 | Documented | `path` of the doc/README/skill updated, or "no usage change" with reason | never N/A: write PASS with the reason |
| 6 | Committed | commits on the MR branch, with any trailers the repo's CI requires | never |
| 7 | Pushed | MR head on GitLab == the reviewed SHA (`sha8`) | never |
| 8 | Integrated | full suite run count, CI pipeline status, no regressions in dependents | no code changed (docs only) |
| 9 | Deployed | deploy job/run id, or PENDING-POST-MERGE + owner when deployable | nothing deployable changed |
| 10 | Verified live | live check output, or PENDING-POST-MERGE + owner | nothing deployable or runtime-loaded changed |

Rules:
- Gate 4 is never N/A when cr_facts `new_public_symbols` is non-empty.
- Gate 8 is never N/A when cr_facts `code_changed` is true.
- Gates 9-10 are `PENDING-POST-MERGE` (not N/A, not PASS) when cr_facts `deployable` is true.
- A FAIL on gates 1-4, 6-8 makes the verdict NOT-READY. PENDING-POST-MERGE does not block READY, but
  the note names who checks it after merge.
- For issue BUILDS (the channel agent building an issue, not reviewing), the builder runs the same 10 gates on
  its own work before opening the MR and puts the table in the MR description.

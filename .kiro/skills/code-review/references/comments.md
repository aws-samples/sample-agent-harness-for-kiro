---
date: 2026-11-03
type: reference
pii: none
tags: [type/reference, topic/code-review]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Review comment format (Conventional Comments + P0-P3)

`<label> (<blocking|non-blocking>, <P0-P3>[, <domain>]): <path:line> <subject>`, then Repro and Fix.

Labels (https://conventionalcomments.org): praise, nitpick, suggestion, issue, todo, question, thought,
chore, note. nitpick, thought and note are always non-blocking.

| Severity | Meaning | Needs |
|---|---|---|
| P0 | data loss, security hole, gate bypass, broken main | Repro + Loss + Blame, blocking |
| P1 | wrong behaviour on a real path, acceptance not met, test weakened without spec | Repro, blocking |
| P2 | likely bug in an edge path, missing test for a branch, maintainability debt | non-blocking unless it compounds |
| P3 | style, naming, polish | non-blocking, `nitpick:` |

- Repro = a failing input, a command and its output, or a quoted line proving the code path.
  No Repro on a P0/P1 = downgrade to `question` (kill-first rule, aidlc-workflows ai-pr-review judge).
- A pre-existing problem not made worse by the MR is at most P2, labelled `note (pre-existing)`.
- Pair every `issue` with a concrete fix. If unsure the problem exists, write `question`.
- Comment on the code, not the person. Phrase asks as requests ("please", "should").

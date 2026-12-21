---
date: 2026-10-21
type: runbook
pii: none
tags:
  - type/runbook
  - scope/git
  - scope/safety
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Runbook: after a git history rewrite

Use this after you purge a committed secret or personal data from git history (for example with
`git filter-repo`). The rewrite itself is the easy part; these steps are what make it stick.

## Before the rewrite
1. **Rotate first.** Any secret that was ever pushed is compromised; rotate it before anything else.
2. **Mirror backup** of the remote (`git clone --mirror`) to a private location.
3. Rewrite in a **fresh clone**, never in your working tree.
4. **Verify fail-closed:** scan the rewritten history for the removed value; a non-zero hit count
   stops the process.
5. Get explicit approval for the force push.

## After the force push
1. **Re-enable branch protection** that you lifted for the push.
2. **Notify every clone owner** to re-clone (or hard-reset to the new history); an old clone can
   push the removed data straight back.
3. **Server-side cleanup:** ask your git host to run garbage collection or purge cached refs, and
   check for forks, merge-request refs and CI caches that still hold the old objects.
4. **Rotate anything else** that was adjacent to the committed secret (tokens in the same file, keys in CI vars).
5. **Independent audit:** a second person or a separate scanner re-checks the new history and the
   remote's other refs.
6. Record a short lesson (one line, impact, rule, how it is now enforced) in the brain.

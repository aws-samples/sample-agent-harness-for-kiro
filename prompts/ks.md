---
date: 2026-03-20
type: kiro-prompt
acronym: KS
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Kiro Sync (KS)

> Not shipped in this pack: `utils/sync_kiro.py`. It is optional tooling you bring yourself; docs/DEPENDENCIES.md says what it does and which parts are public. Until you add it, follow the steps by hand.

**Aliases**: kiro sync, sync kiro, check kiro, align kiro

**Trigger**: `@ks` or say any alias above.

Check for upstream changes in ~/.kiro and align with the golden source.

```
Kiro Sync -- diff and align golden source with ~/.kiro:

1. Run: python3 utils/sync_kiro.py --check
   - Shows all file pairs and their sync status
   - Detects: in-sync, harness-newer, target-newer, conflict

2. If target-newer files found (Kiro CLI update or manual edit):
   - Show the diff for review
   - Run: python3 utils/sync_kiro.py --pull
   - Stage pulled changes in the harness

3. If conflicts found:
   - Show both diffs side by side
   - Resolve manually, then re-run

4. Push golden source:
   - Run: python3 utils/sync_kiro.py --push
   - Verify: python3 utils/sync_kiro.py --check (should show all IN SYNC)

If sync_kiro.py is not available (running outside the harness), manually diff:
  diff {project}/.kiro/steering/ ~/.kiro/steering/
  diff {project}/prompts/ ~/.kiro/prompts/
```

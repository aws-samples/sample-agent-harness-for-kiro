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

# Branch home: remote work returns as a merge request

Work done on a remote host comes home as a reviewed merge request, not a push. After the merge, the remote copy is updated
only for files it has not changed itself.

Tool: `utils/branch_home.py` (with `utils/remote_run.py` for the remote step). Config: `config/branch_home.json`.
Tests: `tests/test_branch_home.py`. The wider picture is in [remote-compute.md](remote-compute.md).

```bash
python3 utils/branch_home.py plan feature-x                 # fetch, ahead/behind, changed files, FLAG lines
python3 utils/branch_home.py land feature-x --title "Add x" # worktree, merge main, tests, push home/feature-x, open the MR
python3 utils/branch_home.py deploy <merge-sha> --dry-run   # reads only
```

Exit codes: 0 ok, 2 bad arguments or protected paths without `--allow-protected` or `--merge` with no forge adapter, 3 merge
conflict, 4 tests failed or could not run, 5 git, ssh or forge error.

1. **Protected paths.** A file matching `protected_paths` (steering, agents, hooks, gate config by default) blocks `land`
   until you pass `--allow-protected`.
2. **Merge.** `--merge` merges only with the head sha pinned and reads the state back as merged. With `forge_adapter: none`
   it is refused before anything happens.
3. **Deploy.** For each changed file the tool compares the remote blob id now with the blob id at `<sha>^1`. Equal, or a new
   file the remote lacks: it is updated. Different: SKIP, never touched. All verdicts come from one read phase, then one
   checkout writes the safe files, under `set -euo pipefail`, so a failure writes nothing.
4. **Never.** Push main, force-push, or merge without being asked.

See T130 and T131 in [THREAT-MODEL.md](THREAT-MODEL.md).

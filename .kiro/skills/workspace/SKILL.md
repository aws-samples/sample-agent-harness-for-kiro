---
name: workspace
description: 'Work on a project ''meta'', check out other branches, review/merge-trial a feature branch, prototype an extension, or run maintenance (PII purge, history audit), inside a gitignored in-repo workspace/ WITHOUT touching the live working tree, branch, or running session. Use when: ''WS'', ''workspace'', ''clean workspace'', ''check out <branch> on the side'', ''review this branch without switching'', ''merge trial'', ''prototype on a copy'', ''sandbox the project'', or before any history rewrite. Reusable in ANY git project. Engine: utils/workspace.py.'
metadata:
  agent: zeus
  pipeline: zeus (direct; no subagent)
  pii: none
  license: MIT
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# WS: Project Workspace (in-repo, gitignored sandbox)

`<repo>/workspace/` is gitignored except its `README.md` (the only tracked file). Each named
workspace inside it is a full checkout of the SAME project you can break freely. The live tree,
its checked-out branch, and the current session never change.

## Pick the mode by what you will do to git
| Task | Mode | Why |
|------|------|-----|
| Review a branch, merge trial, prototype, run tests on another ref | `worktree` | Cheap, shares objects; a branch made here is visible to the live repo (good for merging back) |
| Anything that REWRITES history (filter-repo, PII purge), or must stay invisible to the live repo | `clone` | Refs isolated. `--all-branches` carries every `<remote>/*` branch + real upstream URL |

**Never run filter-repo / `reset --hard` on shared refs in a `worktree` workspace**: refs are
shared with the live repo. History work is `clone` only.

## Commands
```bash
python3 utils/workspace.py init                                   # once per project (idempotent)
python3 utils/workspace.py new review-oss --ref gitlab/feat/oss-harden --branch ws/oss-review
python3 utils/workspace.py new purge --mode clone --all-branches --remote gitlab
python3 utils/workspace.py list
python3 utils/workspace.py remove review-oss            # refuses if dirty; --force to discard
```
Work inside with `git -C workspace/<name> ...` or `working_dir=workspace/<name>`.

## Rules
1. **Init commits only two things**: the `.gitignore` block and `workspace/README.md`
   (stage both explicitly). Nothing else in `workspace/` is ever committed from the live repo.
2. **Merging back** (worktree mode): commit on the workspace branch, then merge that branch from
   the LIVE repo with normal review. Never push a workspace branch to the remote's primary branch.
3. **Clean up** when done (`remove`). `list` shows stale (MISSING) entries rather than hiding them.
4. **Excluded from double-counting walkers**: orphan_detector, sync_brain, brain_linker skip
   `workspace/`. Security/PII scanners deliberately still scan it (fail-safe).
5. **Other projects**: run `python3 <the harness>/utils/workspace.py --root <project> init`: the engine is
   stdlib-only and project-agnostic.

## Integrations
- GHP (`git-history-purge`): `PIIGitCleaner.prepare_fresh_clone` builds its rewrite clone as a
  `clone --all-branches` workspace, so every remote branch is rewritten and the push remote exists.

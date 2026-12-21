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

# Sandboxes: one worktree per session

Parallel agents in one checkout overwrite each other. `utils/sandbox.py` gives each session its own git worktree and
answers the agent's trust prompt for the directories it created itself, and for nothing else.

Config: `config/sandbox.json`. Tests: `tests/test_sandbox.py`.

```bash
python3 utils/sandbox.py ensure --name NAME --sid SESSIONID   # create or reuse, pre-trust
python3 utils/sandbox.py launch-dir --ask "text naming a session id"
python3 utils/sandbox.py list
python3 utils/sandbox.py remove NAME [--go]            # dry run without --go
```

1. **Trust.** A path is trusted only if it resolves, with symlinks followed, to strictly inside the sandbox base. The base
   itself and a sibling such as `<base>-evil` fail. An existing non-empty trust file is never rewritten, so a human's answer
   stands. Trust is written after the worktree exists. `SANDBOX_OFF=1` returns the main checkout and writes nothing.
2. **Links.** Untracked shared state listed in `link_paths` (default `.harness`) is symlinked into each sandbox. A name that
   contains `secret` is never linked.
3. **Remove.** Refuses a sandbox with uncommitted work or unpushed commits. Before it deletes the link_paths symlinks it
   checks where each one points. A link whose target is inside the repo, or inside a directory listed in `source_paths`, is
   removed as a link (never followed). Any other link stops the removal and names the target, because something replaced it.
4. **Git.** Every call is list-form with a literal `git` and an allowlisted subcommand. No shell.

See T124 and T125 in [THREAT-MODEL.md](THREAT-MODEL.md).

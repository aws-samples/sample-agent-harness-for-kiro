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

# Workspace restore: after a restart, one word

After a restart every terminal tab is gone. Remote tmux sessions survived, but their windows did not. Say one word to the
control session (`RESTORE`, see `workflows/workspace-restore.md`) and it brings the sessions back in order, then lists what
is still missing.

Tool: `utils/workspace_restore.py`. Config: `config/workspace_restore.json`. Tests: `tests/test_workspace_restore.py`.

```bash
python3 utils/workspace_restore.py plan            # ordered table, read-only
python3 utils/workspace_restore.py run --go        # do it
```

| # | Step | Evidence it needs |
|---|------|-------------------|
| 1 | preflight | credentials probe and host load. Missing credentials stop the run and print the command for you to type |
| 2 | local tabs | the tab list read back shows every opened name |
| 3 | remote | one tab per detached remote session, after a service check if the host restarted |
| 4 | layout | every listed tab is a known, live session |
| 5 | verify | the session sweep shows each expected session idle or working; dead ones are named |
| 6 | pointers | an idle session gets a DRAFT message naming its start prompt. The tool prints it and never sends it |
| 7 | report | at most five numbered needs-human lines, then one line per area |

1. **Unconfigured means NOT EXECUTED.** Every operating-system action is an argv template in `commands` (`auth_probe`,
   `sessions`, `open_tab`, `arrange`, `list_tabs`, `sweep`). A command you did not set reports `NOT EXECUTED`, and exit 3.
   Nothing is ever marked ok without evidence.
2. **No shell.** Commands run through `utils/argv_guard.py`. Close and kill words are refused.
3. **Never** closes or kills a tab, restarts a shared service, or pushes.

See T132 in [THREAT-MODEL.md](THREAT-MODEL.md).

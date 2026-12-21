---
date: 2026-12-17
type: workflow
acronym: RESTORE
aliases:
- restore
- restore my sessions
- bring everything back
- after the restart
tags:
- type/workflow
- topic/orchestration
- status/active
agents:
  primary: zeus
  pipeline:
  - zeus
pii: none
tier: session
needs: []
description: 'Restore sessions after a restart: plan, preflight, local tabs, remote sessions, layout, verify.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Workspace restore (RESTORE)

After a restart every terminal tab is gone. Remote tmux sessions survived, but their windows did not. Say one word to the
control session and it brings everything back in the right order, then tells you what is still missing.
Tool: `python3 utils/workspace_restore.py`. Config: `config/workspace_restore.json`.

## Steps

1. **Plan first.** `python3 utils/workspace_restore.py plan`. Read the table. It is read-only.
2. **Preflight.** If credentials are missing the run stops and prints the exact command for you. An agent cannot type a
   password or touch a key, so run it yourself and say the word again. No tab opens before this passes.
3. **Local tabs.** Run `python3 utils/workspace_restore.py run --go`. One new tab per session seen in the last day, each
   with the same session id so it keeps its context, staggered by the delay. Sessions at or above 85 percent context start
   from their handoff instead. The control session itself is never restored by this tool.
4. **Remote sessions.** One tab per detached remote session. If the remote host restarted, its service check runs first.
5. **Layout.** Tabs are arranged and listed. Every row must be a known, live session.
6. **Verify.** The session sweep must show every restored session idle or working. Dead ones are named.
7. **Resume pointers.** For an idle restored session the tool prints a draft message that names its start prompt. It never
   sends it. You decide.
8. **Read the report.** At most five numbered needs-human lines, then one line per area. The full table is in the report file.

## Rules

- A step that cannot show evidence is NOT EXECUTED, never ok. A restore that skips a session must look like a failure.
- The tool never closes or kills a tab, never restarts shared services mid-session and never pushes.
- Without `--go` it is a dry run: the table prints and no tab opens.

---
agents:
  primary: zeus
  pipeline:
  - zeus
date: 2026-03-24
type: workflow
acronym: CC
base_prompt: prompts/cc.md
tags:
- type/workflow
- status/active
pii: none
tier: session
needs: []
description: 'Checkpoint state before compaction: must-survive list, key ids, brain sync state.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Context Checkpoint -- the harness (CC)

> Base: Read and execute `prompts/cc.md` first, then apply the additions below.

## Named Checkpoints

If the user says `CC {name}` (e.g., `CC weekly-update-prep`), save the checkpoint to a named file after generating the summary:

```python
from utils.session import save_checkpoint
save_checkpoint('{name}', {
    'objective': '...',
    'completed': [...],
    'open_items': [...],
    'technical_context': {...},
    'notes': '...'
})
```

To load a named checkpoint: `load {name}` reads `sessions/{name}.json` and injects as context:

```python
from utils.session import load_checkpoint
data = load_checkpoint('{name}')
```

To list all named checkpoints:

```python
from utils.session import list_checkpoints
checkpoints = list_checkpoints()  # returns [{name, saved_at, notes, path}]
```

If the user says just `CC` with no name, generate the text summary as usual (no file save).

## Compact gate (before the handoff line)

Before you print the line that says it is safe to compact, run `python3 utils/compact_gate.py check`. Exit 0 means every
check passed. Exit 1 or 3 means do not compact: each failing line names the action. When the tab is about to close, run
`python3 utils/compact_gate.py check --close`. Unknown counts as a fail, so a git timeout never reads as pushed.

## Additional Sections

### Additional: Harness-Specific State
- All pulse file freshness (last_synced timestamps)
- The task list task counts per list + overdue items
- The task tracker task counts + overdue
- Active todo list ID and progress
- Key chat channel IDs and DM IDs used this session
- Email folder discovery (folder names and item counts)
- The docs store library names and site URLs
- OneNote FTS database locations

### Additional: Key IDs to Preserve
- Draft email IDs (draftId, draftChangeKey)
- Meeting IDs for calendar operations
- The task tracker project/task GIDs
- The task list list IDs and task IDs
- chat thread timestamps for ongoing conversations

### Additional: Brain Sync State
- Which pull functions are working vs broken
- Cache file pattern (tmp/*.json for SP and the task list)
- run_brain_sync.py execution time and any timeouts

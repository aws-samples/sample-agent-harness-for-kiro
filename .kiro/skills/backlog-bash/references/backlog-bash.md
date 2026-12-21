---
agents:
  primary: zeus
  pipeline:
  - zeus
  - hephaestus
date: 2026-04-07
type: workflow
acronym: BB
tags:
- type/workflow
- status/active
pii: none
tier: build
needs:
- ticketing
description: Execute backlog items in rank order with task locks and interrupt checks.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Backlog Bash (BB)

> Systematically execute backlog items one by one with source refresh, inbox checks, reprioritization, and commit gates between items.

## Trigger
"BB", "backlog bash", "knock out the backlog", "work through the backlog"

## Project Scope Gate

Resolve backlog path and the task list list based on CWD (same as BR):
```bash
HARNESS_HOME="$(cd "$(dirname "$0")/.." && pwd)"
if [ "$(pwd)" = "$HARNESS_HOME" ]; then
  BACKLOG_PATH="projects/backlog.md"
  TODO_LIST="harness Backlog"
  TRACKING_PREFIX="the harness"
else
  PROJECT_NAME="$(basename $(pwd))"
  CONTEXT=$(python3 "$HARNESS_HOME/utils/project_context_filter.py" "$PROJECT_NAME" 2>/dev/null)
  BACKLOG_PATH="projects/backlog.md"
  [ ! -f "$BACKLOG_PATH" ] && BACKLOG_PATH="docs/backlog.md"
  TODO_LIST=$(echo "$CONTEXT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('todo_list',''))" 2>/dev/null)
  [ -z "$TODO_LIST" ] && TODO_LIST="$PROJECT_NAME Backlog"
  TRACKING_PREFIX=$(echo "$PROJECT_NAME" | tr '[:lower:]' '[:upper:]' | tr '-' '_' | cut -c1-3)
fi
```

Throughout this workflow, substitute:
- `projects/backlog.md` → `$BACKLOG_PATH`
- "harness Backlog" the task list list → `$TODO_LIST`
- `DEV-NNN` → `$TRACKING_PREFIX-DEV-NNN`

## Modes

- **Interactive (default)**: `BB`: present each item, wait for approval before executing
- **Autonomous**: `BB auto` or `BB fa`: execute all items without stopping (respects stop conditions)

---

## Step 0: Initialize

1. Read `projects/backlog.md`: load all Open items
2. Run `python3 utils/backlog_audit.py`: cross-reference git commits, flag items that may be complete
3. For any item with matching commits: verify deliverables exist, mark ✅ COMPLETE in backlog.md
4. **Check active task locks**:
   ```python
   from utils.session_lock import list_task_locks
   locks = list_task_locks()
   ```
   Display any active locks: `🔒 {task_id} locked by {holder} since {acquired} (TTL: {ttl}m)`
   Locked items are excluded from the execution queue (another session owns them).
5. **Write continuation state** (enables resume after context compaction):
   ```python
   import json, datetime
   json.dump({"started": datetime.datetime.now().isoformat(), "current_task": "initializing", "items_completed": 0},
             open("tmp/bb-active.json", "w"), indent=2)
   ```
6. Report: "N items audited, M newly completed, K remaining open, L locked"

## Step 1: Rank Queue

Sort open items by score:
```
Score = (priority × 100) + (partial × 50) + (unblocked × 30) - effort_penalty

priority:  P0=4, P1=3, P2=2, P3=1
partial:   1 if status=PARTIAL (momentum bonus)
unblocked: 1 if all deps are ✅ COMPLETE
effort:    S=0, M=10, L=20 (prefer quick wins on tie)
```

Present ranked queue as table:
```
| # | Item | Priority | Status | Effort | Score | Lock | Deps |
```
- **Lock** column: `🔒 {agent}` if locked by another session, `-` if free
- Locked items appear in the table (for visibility) but are NOT selectable for execution

End with: "Suggested next: {top item}. Approve / Skip / Reprioritize / Stop?"

**Autonomous mode**: Skip the question, proceed to Step 2 with top item.

## Step 2: Pulse Check (between every item)

Quick refresh: do NOT run full SOS. Just check for interrupts:

1. `email_inbox(unreadOnly=true, limit=5)`: new emails since last check?
2. `get_channel_history(channel_id="cfg('chat.channels.sa_team')", limit=3)`: new chat in the architect-team channel?
3. `git status --short`: external changes to working tree?

**If new P0 signal detected** (urgent email from key contacts (from config), @mention, or blocking issue):
- **Interactive**: Surface it. "⚡ P0 interrupt: {summary}. Preempt queue? (yes/no/defer)"
- **Autonomous**: Auto-insert at top of queue if from key contacts. Otherwise defer to end.

**If nothing new**: Print "✅ No interrupts" and proceed.

## Step 3: Execute Item

**Update continuation state** (so resume knows where we are):
```python
import json, datetime
json.dump({"started": open("tmp/bb-active.json").read() if os.path.exists("tmp/bb-active.json") else "now",
           "current_task": task_id, "items_completed": completed_count},
          open("tmp/bb-active.json", "w"), indent=2)
```

**Before starting work**, acquire the task lock:
```python
from utils.session_lock import task_lock, is_task_locked

with task_lock(task_id, agent="zeus") as held:
    if not held:
        info = is_task_locked(task_id)
        print(f"⚠️ {task_id} locked by {info['holder']}: skipping")
        # move to next item in queue
    # ... execute the 8-step pattern inside the lock context
```

The lock is held for the duration of execution (TTL: 240 minutes).
It auto-releases when the context manager exits (on commit, completion, or error).

Follow the **8-step task pattern** from steering rules.md:

```
a. AUTHENTICATE: refresh AWS creds if needed (skip for local-only)
b. REVIEW: read existing code, understand requirements, check integration surface
c. IMPLEMENTATION: build the solution
d. TESTING: validate functionality
e. CHECK: verify logging, tagging, deployability
f. FIX: iterate until it works end to end
g. COMMIT: git add <specific files> && git commit (NEVER git add .)
h. SUMMARY: print to screen:
   - What was built
   - Files modified
   - Test results
   - Next suggested item
```

**Commit message format**: `feat(DEV-NNN): {description}`

**Push to all remotes** after commit:
```bash
git push origin main && git push gitlab main  # (or whatever remotes exist)
```

## Step 4: Update Backlog

1. Update `projects/backlog.md`:
   - Move item from Open to Completed section
   - Update status line with completion date and commit hash
   - Update summary counts
2. Check if completing this item unblocks others, if so, note in summary
3. **Task lock auto-releases** when the `task_lock()` context manager exits.
   If the session crashes, the lock expires after TTL (240 min) or is cleaned up
   by PID liveness check on next `list_task_locks()` call.

## Step 5: Loop or Stop

**Interactive mode**:
- Print item summary + updated queue
- "Completed DEV-NNN. Next: DEV-MMM ({title}, {effort}). Approve / Skip / Stop?"
- On "Stop" → go to Step 6

**Autonomous mode**:
- Continue to next item unless stop condition hit:
  1. All items complete
  2. P0 inbox interrupt (from Step 2)
  3. Deployment gate (AWS deploy needs explicit approval per steering)
  4. Token budget >90%
  5. 3 consecutive failures on same item → skip + flag
- When stopped → go to Step 6

**Loop**: Return to Step 1 (re-rank. Priorities may have shifted after completing an item)

## Step 6: Session Summary

Clean up continuation state:
```python
import os
os.remove("tmp/bb-active.json") if os.path.exists("tmp/bb-active.json") else None
```

Merge BB branch back to main (if auto-branched):
```bash
if [ -f tmp/bb-branched ]; then
  BRANCH=$(git branch --show-current)
  git checkout main && git merge --no-ff "$BRANCH" -m "chore(BB): merge $BRANCH" && git branch -d "$BRANCH"
  rm -f tmp/bb-branched
fi
```

Print final report:
```
## BB Session Summary

**Items completed**: N
**Items skipped**: M
**Items remaining**: K

| # | Item | Status | Commit |
|---|------|--------|--------|

**Backlog health**: P0=X, P1=Y, P2=Z open
**Next session start**: DEV-NNN ({title})
```

---

## Quick Reference

| Command | Effect |
|---------|--------|
| `BB` | Interactive mode: approve each item |
| `BB auto` | Autonomous: execute all, pause on P0 interrupts |
| `BB status` | Show current queue without executing |
| `BB skip` | Skip current item, move to next |
| `BB stop` | End session, print summary |
| `BB inject DEV-NNN` | Add item to top of queue |
| `BB reprioritize` | Re-read backlog.md and re-rank |

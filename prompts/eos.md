---
date: 2026-03-20
type: kiro-prompt
acronym: EOS
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# End of Session (EOS)

**Aliases**: snapshot, save state, capture state, end session, wrap up, end of day, wind down

**Trigger**: `@eos` or say any alias above.

Triggers: "snapshot", "save state", "capture state", "end session", "session summary"

> NOTE: restart-family triggers ("restart", "I need to restart my machine", "about to reboot",
> "prep for restart") route to **RS** (`prompts/rs.md` / `workflows/restart.md`),
> NOT EOS. RS is the lean mid-flight restart-prep workflow (context check → document → commit →
> push → start-prompt → "Safe to restart?"). EOS is the full end-of-day wind-down. If the user
> says "restart", do NOT run EOS.

Quick capture of project state for context recovery. Designed to be FAST, no tests, no stats gathering, just capture what matters for resumption.

```
Session snapshot: capture state for context recovery:

1. SUBMODULES: for each submodule (git submodule status):
   a. cd into submodule, ensure on main/master branch
   b. git fetch --all
   c. git pull --rebase origin main (or master)
      - If rebase conflicts: git rebase --abort, report conflict, skip push for this submodule
   d. Review uncommitted changes (git status), commit if appropriate:
      - git add <changed-files> (not git add .)
      - git commit -m "chore: update from {parent-project} session"
   e. Push to ALL remotes: git remote -v, then git push <remote> main for each
   f. cd back to parent repo
   g. If submodule pointer changed: git add <submodule-path>
   Report: submodule name, branch, commits pushed, action taken
2. DONE THIS SESSION: list changes with commit hashes (git log since session start)
3. KNOWN ISSUES: anything broken, blocked, or stale right now
4. WORK IN PROGRESS: uncommitted changes (git status), open TODO lists
5. NEXT STEPS: top 3-5 priorities when resuming, any approaching deadlines
6. DEFERRED TASKS: if the user said "do this next session", "run this at next start",
   "for next SOS", or similar during this session, create a deferred task file:
   ```
   inbox/deferred-YYYY-MM-DD-{slug}.md
   ```
   With front matter:
   ```yaml
   ---
   type: deferred-task
   trigger: next-sos
   created: {ISO timestamp}
   source: session
   pii: none
   ---
   # {Task description}
   {Details from the user's request}
   ```
   Confirm: "📌 Deferred N task(s) to next SOS"
7. KEY CONTEXT: design decisions, workarounds, API quirks, important IDs/paths
   that would be lost if context is cleared

Write to docs/session-summary-YYYY-MM-DD.md.
Commit with a detailed message containing all sections above
(so git log alone is enough to recover context without reading the file).
```

---

---

## Harness Context Overlay (for non-harness projects)

When running EOS in a project OTHER than harness, and the harness brain vault exists at
`{vault}`, write session state back to the originating
project AND update the harness tracking for cross-project awareness.

**When to activate**: CWD is NOT the harness vault, but the harness pulse files exist.
**When to skip**: CWD IS the harness vault (full harness EOS handles everything), or pulse files don't exist.

### Step 1: Detect project context
```bash
python3 {vault}/utils/project_context_filter.py "$(basename $(pwd))"
```
Returns: `project_name`, `keywords`, `channels`, `contacts`, `todo_list`.

### Step 2: Cross-project the task list update
If the project has a mapped `todo_list`, mark completed items in that list:
- Cross-reference session git commits against the task list items in the project's list
- Mark completed items via `tasks operation=complete`

### Step 3: Write session summary to current project
Write `docs/session-summary-YYYY-MM-DD.md` in the current project directory (not the harness).
Commit and push in the current project repo.

### Step 4: Notify the harness brain (optional)
If significant work was done (>3 commits or deliverable shipped), write a brief note to
`{vault}/inbox/cross-project-{project}-{date}.md`
so the next harness SOS picks it up. Format:
```yaml
---
type: cross-project-update
project: {project_name}
created: {ISO timestamp}
source: eos-overlay
pii: none
---
# {project_name} session update
- Commits: {count}
- Key changes: {summary}
```
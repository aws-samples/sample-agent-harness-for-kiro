---
date: 2026-04-07
type: kiro-prompt
acronym: SOS
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Start of Session (SOS)

**Aliases**: good morning, start session, where were we, what's the state, session start

**Trigger**: `@sos` or say any alias above.

Run at the beginning of any session to re-orient on the **current project**.
This prompt is project-agnostic: it works in any repo. Project-specific extensions
(e.g. the harness brain sync, email/chat scans) belong in that project's `workflows/` directory.

```
Session start for {project}: get up to speed:

--- PROJECT STATE ---
1. Read the latest session summary (docs/session-summary-*.md, most recent by date)
2. git log --oneline -10 (what happened recently)
3. git status (any uncommitted work)
4. Check inbox/ for unprocessed items (if inbox/ exists)
   - Standard items: process normally
   - **Deferred tasks** (front matter contains `type: deferred-task`):
     - If `trigger: next-sos` → auto-execute or present for approval
     - Display: "⏰ Deferred from prior session: {task description}"
     - After processing, move to inbox/archive/ (create if needed)
   - If >5 deferred tasks pending, warn: "⚠️ Deferred task backlog. Review and prune"
5. Lightweight environment check (do NOT run full test suites):
   - Verify entry point exists: ls main.py or ls package.json
   - If python: python3 -c "import sys; print(sys.version)" and check imports work
   - If node: node --version
   - If main.py has --validate: python3 main.py --validate (only if fast <10s)
   - Skip --test entirely: full tests are for dev time, not session start
6. Check for TODO/FIXME in recent commits: git diff HEAD~5 | grep -i 'todo\|fixme\|hack'
7. Check docs/ for any backlog, roadmap, or status docs

--- SUBMODULES (if any: git submodule status) ---
8. For each submodule:
   a. git submodule update --init (ensure initialized)
   b. cd into submodule, checkout main/master branch
   c. git fetch --all
   d. git pull --rebase origin main (or master)
   e. If rebase conflicts: abort rebase, report conflict, skip submodule
   f. cd back to parent
   g. If submodule pointer changed: stage it (git add <submodule>)
   Report: submodule name, branch, commits pulled, action taken

--- PROJECT ROADMAP ---
9. If docs/roadmap.md or docs/backlog.md exists, read and summarize open items
10. If pyproject.toml or package.json exists, note the project version

--- PRESENT ---
Present as concise bullets:
- What was last worked on
- Known issues or blockers
- Unprocessed inbox items
- Open roadmap/backlog items
- Task overview using Eisenhower quadrant format
  - Source tasks from: inbox/, docs/, git log, session summaries, TODO/FIXME in code
  - Assign A#/P#/D#/X# reference IDs
  - End with counts: 🔴 A=N  🔵 P=N  🟡 D=N  ⚪ X=N  -- Total: N
```

---

## Harness Context Overlay (for non-harness projects)

When running SOS in a project OTHER than harness, and the harness brain vault exists at
`{vault}`, inject filtered context from cached pulse
files. This gives you awareness of your day without drowning in cross-account noise.

**When to activate**: CWD is NOT the harness vault, but the harness pulse files exist.
**When to skip**: CWD IS the harness vault (full harness SOS handles everything), or pulse files don't exist.

### Step 1: Detect project keywords
Run the project context filter to get keywords for the current project:
```bash
python3 {vault}/utils/project_context_filter.py "$(basename $(pwd))"
```
This returns a JSON object with: `project_name`, `keywords`, `channels`, `contacts`, `todo_list`.

### Step 2: Read and filter the harness pulse files
Read these cached files (written by the harness brain sync, usually <24h old):
- `brain/knowledgebases/calendar-pulse.md`: filter for meetings matching project keywords
- `knowledgebases/chat-pulse.md`: filter mentions/action items matching project channels or keywords
- `brain/knowledgebases/mail-pulse.md`: filter for emails matching project contacts or keywords
- `brain/knowledgebases/task-radar.md`: filter for the task list items in the project's list or matching keywords
- `knowledgebases/reply-gap-pulse.md`: filter for reply gaps involving project contacts

### Step 3: Present as "Context from the harness Brain"
After the project-local quadrant, add a section:
```
## 🧠 Harness Context (filtered for {project_name})

### Today's Relevant Meetings
- {filtered calendar items, or "None today"}

### chat Activity
- {filtered mentions/action items, or "No project-related activity"}

### Email
- {filtered items, or "Clean"}

### Cross-Project the task list
- {filtered the task list items from the project's list}
```

### Step 4: Merge into quadrant
Any action items from the harness context that are urgent should be added to the project
quadrant with source = "chat", "Email", or "Calendar". This gives a unified view.

---

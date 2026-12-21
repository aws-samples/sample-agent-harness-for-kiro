---
date: 2026-03-20
type: kiro-prompt
acronym: PI
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Project Inbox (PI)

**Aliases**: project inbox, check inbox, inbox, what's in the inbox, triage inbox

**Trigger**: `@pi` or say any alias above.

Check and process the project's inbox/ directory.

```
Check {project} inbox and triage:

1. List all files in inbox/ (if it exists)
2. For each item:
   - Verify it has valid YAML front matter per the Inbox Note Standard
     (date, type, status, requestor, priority -- see knowledgebases/inbox-note-standard.md)
   - If missing front matter: add it (infer fields from content, ask if unsure)
   - Read/preview the content and summarize in 1-2 lines
3. Classify each item:
   - Audio/video -> transcription candidate (move to tmp/, transcribe with your own tool if requested)
   - Meeting doc (.docx/.md with date prefix) -> meeting-notes/
   - Reference material -> knowledgebases/
   - Action request -> extract task, add to the task list or the task tracker
   - Done items (status: done with completion_note) -> inbox/archive/
   - Unknown -> present for manual classification
4. Present as a table:

| # | File | Type | Requestor | Status | Summary | Proposed Action |
|---|------|------|-----------|--------|---------|----------------|

5. Wait for approval before moving/processing any files
6. When completing an item: set status: done, completed_date, and completion_note BEFORE archiving
7. After processing, inbox/ should be empty (or contain only items explicitly deferred)
```

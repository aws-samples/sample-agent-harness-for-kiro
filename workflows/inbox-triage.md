---
date: 2026-05-11
type: workflow
acronym: IT
tags:
- type/workflow
- status/active
agents:
  primary: iris
  pipeline:
  - iris
pii: none
tier: daily-ops
needs:
- mail-calendar
- chat
- docs-store
description: Triage incoming mail, chat and shared docs with staleness and already-replied checks.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Inbox Triage (IT)

## Trigger
Daily or on-demand. Run as part of morning briefing or standalone.

## Step 0: Pre-flight Check

Before making any MCP calls, verify connectivity:

1. **Email**: `email_search(query="test", limit=1)`: confirm non-error response
2. **chat**: verify chat-mcp responds (health check or lightweight call)
3. **the docs store**: `docs_list_sites()`: confirm auth valid

If any source fails pre-flight:
- Log which source is unavailable
- Continue with available sources only
- Report degraded sources in output summary

## Steps

### 1. Email Triage

```
try:
```
1. Search IMPORTANT folder for unread/recent items: `email_search` with date filter
2. Search Direct folder for unread items
3. Search Other folder for items from last 24h: flag anything from key contacts and key customers (config)
4. For each flagged item: read full thread, extract action items, add to the task list
   - **Entity Lookup (optional local research assistant)**: For senders not immediately recognized, run `local_rag_search("{sender name}")` to find brain context, who are they, which projects/meetings are they connected to, what's the relationship? This prevents "⚠️ unknown" flags when the person IS in the brain but under a different name or context.
5. **Verify**: confirm the task list creation succeeded (check return value for each item)
```
except: log "Email triage failed: {error}", continue to next source
```

### 2. File Inbox Triage
1. Check `inbox/` directory for new files (exclude `archive/`)
2. Classify: audio → transcriptions/, meeting docs → meeting-notes/, reference → knowledgebases/
3. Move processed files, add front matter if markdown
4. **Track**: record list of moved files for commit step

### 3. The docs store Triage

```
try:
```
1. List files modified in last 24h on team site: `docs_list_files` sorted by Modified
2. Flag new OneNote modifications in the meeting-minutes folder
3. Flag new documents in the watched document folders
```
except: log "the docs store triage failed: {error}", continue
```

### 4. chat Triage

```
try:
```
1. Check P0 channels (cfg('chat.channels.sa_team'), cfg('chat.channels.account_team')) for new messages
2. Scan P1 channels for activity
3. Search for @mentions
```
except: log "chat triage failed: {error}", continue
```

## Step 5: Commit & Push

After all sources processed:

1. `git add inbox/ meeting-notes/ knowledgebases/` (only files moved/created during this triage)
2. `git commit -m "chore(IT): inbox triage. N items processed, M actions created"`
3. `git push origin main && git push gitlab main`
4. If push fails: retry once, then warn in output

## Output

Present a summary table:

| Source | Status | Items Found | Actions Created |
|--------|--------|-------------|-----------------|
| Email (IMPORTANT) | ✅/⚠️/❌ | N | M |
| Email (Direct) | ✅/⚠️/❌ | N | M |
| File inbox | ✅ | N moved | - |
| the docs store | ✅/⚠️/❌ | N new | - |
| chat | ✅/⚠️/❌ | N mentions | M actions |
| **Git** | ✅/❌ | - | Committed + pushed |

- ✅ = source processed successfully
- ⚠️ = source returned data but with warnings
- ❌ = source unavailable (pre-flight failed or runtime error)

If any source was ❌, note: "Run IT again after fixing: {source} (likely: credential refresh needed)"

---
agents:
  primary: hermes
  pipeline:
  - hermes
date: 2026-03-28
type: workflow
acronym: WD
tags:
- type/workflow
- status/active
pii: none
tier: daily-ops
needs: []
description: External web discovery of relevant developments, filed for triage.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Web Discovery (WD)

> Search external sources for developments relevant to the harness and the scheduler.
> Agent: harness-learning-triage (has web_search access via agent session).

## Trigger
- SOS warns "No web discovery in >14 days" → run manually
- Manual: "run web discovery" or "WD"
- The scheduler's weekly discovery task covers this automatically

## Steps

### 1. Search (3 queries)
```
web_search("agentic AI developer tools MCP framework 2026")
web_search("AI agent productivity system personal knowledge graph obsidian 2026")
web_search("Strands agents steering hooks guardrails 2026")
```

### 2. Filter
For each result, evaluate:
- Does it directly impact the harness or scheduler capabilities? → Keep
- New agent framework or tool competing with our approach? → Keep
- AWS service update affecting our stack? → Keep
- General news, marketing, incremental? → Skip

### 3. Write to changelog
Append to `knowledgebases/examples-changelog.md`:
```markdown
## Web Discovery: YYYY-MM-DDTHH:MM:SS

### {source_domain}: {title}
{url}
{2-3 sentence summary}
```

### 4. Triage
Run triage_learning_findings() or invoke LT workflow to route findings.

### 5. Update manifest
Add any new repos/sources to Watch List in examples-manifest.md.

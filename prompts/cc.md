---
date: 2026-03-20
type: kiro-prompt
acronym: CC
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Context Checkpoint (CC)

**Aliases**: context checkpoint, save context, checkpoint, context getting full

**Trigger**: `@cc` or say any alias above.

Capture full session state for context window recovery. Use when context is getting large or before a complex operation that might require a restart.

```
Context checkpoint -- capture everything needed to resume:

1. OBJECTIVE: What is the overall goal of this session?
2. USER GUIDANCE: Any specific instructions or preferences stated by the user
3. COMPLETED: Everything accomplished so far (with specifics -- file paths, commit hashes, API results, key decisions)
4. TECHNICAL CONTEXT:
   - Key files modified (with summaries of changes)
   - Commands executed (most frequent/recent first)
   - API calls made and their results
   - Important IDs, paths, URLs discovered
5. TOOLS EXECUTED: Significant tool calls and their outcomes
6. NEXT STEPS: What remains, in priority order
7. TODO LIST: Current state of any active todo list
8. FACTUAL RECORD: Files read, data discovered, decisions made -- anything that would be expensive to re-derive

Format as a structured summary that can be injected as context in a new session.
Present to user for review -- do not save to file unless asked.
```

## Pre-compaction extraction

(Idea from Hermes Agent by Nous Research, https://github.com/NousResearch/hermes-agent, MIT. Our wording; no text or code copied.)

Before context compaction occurs, extract and preserve these high-value items that are easily lost in summarization:

1. **Commitments made**: Any promise to the user or external party (deadlines, deliverables, follow-ups)
2. **Decisions with rationale**: Why approach A was chosen over B. The reasoning is harder to reconstruct than the decision itself
3. **Key IDs and references**: Channel IDs, thread timestamps, email conversation IDs, commit hashes, task IDs. Anything that enables future tool calls
4. **User corrections**: Any time the user said "no, actually..." or corrected agent behavior. These are proto-instincts
5. **Remaining work state**: Exact position in multi-step workflows (which step, what's blocked, what's next)

These items MUST survive compaction intact. When Kiro's context compaction fires, the summary it produces should be checked against this list, if any item is missing from the compacted context, re-inject it explicitly.

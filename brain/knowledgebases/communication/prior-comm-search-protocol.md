---
date: 2026-06-05
type: reference
tags:
  - type/reference
  - scope/agents
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Prior Communication Search Protocol

Reusable instruction block for any workflow/agent that drafts outbound communications.
Include this via resource reference in agent configs or inline in workflow steps.

## Purpose

Before drafting ANY email or message to a recipient, search prior communications to:
1. Match established tone and formality level
2. Avoid repeating what was already said
3. Maintain relationship continuity
4. Reference shared context naturally

## Protocol

### Step 1: Resolve Contact
From the recipient name/email, determine:
- Their people card (if exists): `people/{slug}.md`
- Their email address
- Their chat user ID / DM channel ID (verify the ID by name before use)

### Step 2: Search Email History (last 30 days)
```
email_search(query="{recipient_name}", folder="sentitems", limit=10, startDate="{30_days_ago}")
```
For the most recent 3 threads, read the full conversation:
```
email_read(conversationId="{id}", format="markdown")
```

Extract:
- Greeting style used (Hi/Hey/Dear/Hello + first name vs full name)
- Sign-off style (Best/Cheers/Thanks/BR)
- Tone (formal/semiformal/casual)
- Topics discussed recently
- Any open commitments or follow-ups

### Step 3: Search Chat History (last 14 days)
If the chat DM channel is known:
```
get_channel_history(channel_id="{dm_channel}", limit=20)
```

Extract:
- Message style (long-form vs short bursts)
- Emoji usage patterns
- Response time patterns
- Topics discussed

### Step 4: Compile Context Brief
Produce a 3-line context brief for the drafter:
```
Tone: {formal|semiformal|casual} | Greeting: {pattern} | Sign-off: {pattern}
Recent topics: {comma-separated list of last 3 topics}
Open threads: {any unresolved commitments or follow-ups}
```

### Step 5: Feed to Drafter
Pass the context brief as input to calliope/clio alongside the drafting request.
The drafter MUST match the established tone and reference shared context naturally.

## When to Skip
- New contact (no prior history) → use default professional tone
- System notifications → no tone matching needed
- Internal tooling messages → skip

## Integration Points
- **Outbound email drafts**: before the drafter runs
- **Chat compose workflow (SC)**: before composing the message
- **Report workflows** (weekly or monthly reports): not applicable (structured format)

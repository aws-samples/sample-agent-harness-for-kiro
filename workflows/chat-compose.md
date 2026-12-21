---
date: 2026-06-05
type: workflow
acronym: SC
agents:
  primary: calliope
  pipeline:
  - calliope
  - aletheia
  conditional:
  - chiron
tags:
- type/workflow
- status/active
pii: none
tier: daily-ops
needs:
- chat
description: Compose a structured chat post (blocks when the content is structured), draft-first.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# chat Compose (SC)

Compose and post a structured chat message with proper formatting.

## Agent Pipeline

```
calliope (draft) → aletheia (fact-check, if factual claims) → [chiron (if customer-facing)]
```

## Trigger
"SC", "chat compose", "post to chat", "share on chat"

## Steps

### 1. Context + Prior Communication Search
- What is being shared? (meeting minutes, status update, escalation, resource link)
- Which channel? (check channel list for correct ID)
- Who should be tagged?
- Is this a thread reply or new message?
- **Prior DM/thread search**: If replying to someone or posting about a person:
  - `get_channel_history(channel_id="{dm_or_channel}", limit=10)`: match tone
  - Extract: formality level, emoji usage, typical message length

### 2. Draft (calliope)
Format using chat conventions:
- Emoji prefix for message type (:memo: minutes, :rotating_light: escalation, :rocket: announcement, :white_check_mark: completion)
- Bold title on first line
- Tag relevant people with <@SLACK_ID>
- Use bullet points for key items
- **Hyperlink resources + contacts by default**: verified URLs only (`<url|text>`, or a `rich_text` link cell in a table). NEVER fabricate a URL or user ID. Unverified -> plain text, never a link.
- Keep under 2000 chars (chat preview limit)
- Match tone from prior communication search

### 2.5 Block Suggestion (MANDATORY: every draft)
Run `suggest_blocks(content)` from `utils/chat_blocks.py` and present the recommended
layout with a ONE-LINE rationale before composing. This is a hard requirement.
- **Short-DM class** (<40 words, <=2 lines, no severity) -> plain mrkdwn via `post_message`;
  emit NO rationale line (classify, don't narrate). Blocks are overkill for a quick DM.
- **Structured content** -> compose blocks via `utils/chat_blocks.py` (header/section/fields/
  table/context). Tabular data -> `table` block (with `<=4` data rows, prefer `section`+`fields`).
  Key:value -> `section`+`fields`. Severity -> `alert`/emoji section.
- **Table width:** chat has no column-width control (only `align` + `is_wrapped`).
  Use `Blocks.table()` (wraps every column by default), keep <= 4 columns and cells <= ~15 words,
  and act on any `validate()` width/column warning before presenting. If it still reads wide,
  use one section per item instead.
- See `knowledgebases/chat-blockkit-reference.md` for the content-shape -> block rule table + anti-patterns.

### 3. Fact-Check (aletheia): if message contains factual claims
- Run aletheia in gate mode: `use_subagent(agent_name="aletheia", query="gate: {draft}")`
- Skip for pure status updates, acks, or social messages
- If FAIL: fix claims before proceeding

### 3.5 Growth Review (chiron): if customer/leadership-facing channel
- Only for: a shared channel with external stakeholders, leadership channels
- Skip for: internal DMs, casual channels, team banter
- If avg < 4.0: present upgrade suggestions

### 3.7 Validate (before presenting)
Run `validate(payload)` from `utils/chat_blocks.py`: <=50 blocks, table <=10k chars, text
fallback present, no leaked `**`. If any block is invalid, `degrade_to_mrkdwn()` that block
rather than fail the send. (chat's `blocks.validate` API is authoritative on conflict.)

### 4. Present draft for review before posting
Show the composed layout (blocks or plain) + the suggested-block rationale (unless short-DM class).

### 5. Post (draft-first: only on explicit "send it" / "post it")
- Approve the exact call: after the gate blocks it once, run `python3 hooks/lib/approve.py --last`, then repeat the identical call within 120 seconds
- Blocks -> `post_block_message` (pass `blocks` + `text` fallback). Plain -> `post_message`.
- Thread reply -> `replyTo` (add `reply_broadcast: true` for "reply+"/"broadcast").
- Footer `_[sent via harness]_` is auto-appended by the composer; semicolons auto-stripped.
- Mark the channel unread after posting.

### 6. If cross-posting needed, adapt format for each channel's audience

## Channel Reference
- account-team channel: cfg('chat.channels.account_team') (internal team updates)
- architect-team channel: cfg('chat.channels.sa_team') (architect team, includes account managers)
- opportunities channel: <chat-id> (opportunity / project channel)

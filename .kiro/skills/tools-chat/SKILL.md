---
name: tools-chat
description: 'chat messaging tools. Use when: posting, searching, reacting, uploading files, or managing chat channels.'
metadata:
  version: 1.0.0
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# chat Tools

Key tools: post_message, search, get_messages, get_thread, lookup_user, add_reaction, upload_file, get_channel.

## Posting Protocol (MANDATORY)

1. Present message text in chat first, never post without user seeing it
2. Wait for explicit "send it" / "post it" confirmation
3. When confirmed:
   b. Replace any semicolons (;) with commas in the message text
   b2. Scan for `#` that is NOT a real `#channel-name`: chat auto-linkifies `#` + text/digits into a channel mention. Rewrite list/rank refs ("#2" -> "item 2" / "the second"), counts ("#8" -> "8"), and hashtags. A leading `#` is correct ONLY for a deliberate `#channel` mention.
   c. After the user says "send it", call `post_message`; the outbound gate blocks it once and logs it. The user (or you, on their explicit yes) runs `python3 hooks/lib/approve.py --last`, which writes a token bound to that exact call (valid 120 seconds). Then repeat the identical call. Do not pass a confirm flag as a tool parameter: strict tool schemas strip unknown parameters.
4. Always include `_[sent via harness]_` suffix
5. For thread replies, use `replyTo` parameter (NOT `thread_ts`: silently dropped)

The safety hook BLOCKS a send unless a fresh token file exists. Writing the token after the user's
"send it" is what proves the user just approved. Without it you get: "BLOCKED: requires user approval."

## External channels

For a chat channel that includes external customer contacts, follow your organisation's policy for
shared external channels. Check any prerequisites read-only, then hand the user the manual steps plus drafts.
Never create or invite to an external channel on the agent's own initiative.

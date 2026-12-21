---
name: tools-mail-calendar
description: 'mail email and calendar tools. Use when: reading, drafting, searching email, or viewing calendar.'
metadata:
  version: 1.0.0
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Email & Calendar Tools

Key tools: email_inbox, email_read, email_search, email_draft, email_reply, email_send, email_forward, calendar_view, calendar_meeting, tasks, todo_lists.

## CRITICAL: email_reply and email_send have NO draft mode. They send immediately.
Always present draft in chat first. Only call after explicit "send it".
Calendar ID: read from cfg('calendar.primary_id').

---
name: calendar-scheduling
description: 'Schedule and manage meetings through a calendar connector: find times, check free/busy, book rooms, create/update/cancel meetings, recurring series, out-of-office blockers that notify configured team lists, and people lookup. Use when: ''set up a meeting'', ''schedule X with Y'', ''find a time'', ''book a room'', ''out of office'', ''I''m off next week'', ''block my calendar'', ''cancel/move my meeting''. Read first, draft and confirm before every write.'
metadata:
  agent: zeus
  pipeline: resolve people -> read (free/busy, suggestions, rooms) -> present draft -> user 'send it'/'book it' -> confirm token -> write -> read back
  version: 1.0.0
  pii: none
  connectors: [mail-calendar]
  tags:
  - type/skill
  - tool/calendar
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Calendar scheduling

Connector: `<mail-calendar-mcp>` (any calendar MCP with list/get/create/update/cancel,
free/busy and people lookup, for example a Microsoft Graph or Google Calendar MCP).
User settings live in `config/harness.yaml`: `identity.email`, `identity.timezone`,
`calendar.working_hours`, `calendar.video_link`, `ooto.*` (see section 3).

> Calendar writes send real invitations. Every write is draft-first and gated by the
> confirm token from the core rules (draft, wait for an explicit "send it", then write).

## 0. Always

1. Resolve every person with the connector's people lookup before using an email. Never invent an email.
2. Verify every day-of-week with a tool (`python3 -c "import datetime; print(datetime.date(2026,1,5).strftime('%A'))"`) before showing it.
3. Before scheduling with someone, check the mail thread AND the chat conversation for a time you already agreed.
4. Present the draft (subject, date + day name, time + timezone, duration, attendees, room,
   video link, body, send-invitations flag) and WAIT for "send it" / "book it". Then write the
   confirm token and make the write call. Without a fresh token the outbound hook blocks the write.
5. After a write, read it back (`list` / `get`) and report the meeting id.
6. While testing, turn invitations off and test only on your own calendar. Clean up and confirm
   the object is gone. Record any surprise side effect (an auto-added video link, a required
   parameter) in this skill.

## 1. Tool map (generic)

| # | Job | Typical tool | Notes |
|---|-----|--------------|-------|
| 1 | My meetings in a window | `list_meetings` | Returns ids for update/cancel |
| 2 | One meeting | `get_meeting` | Series master vs one occurrence is often a required flag |
| 3 | Free/busy | `get_schedule` | Qualify the tool name if two servers expose the same name |
| 4 | Ranked times for a group | `get_suggested_times` | Include yourself; restrict to working hours |
| 5 | Room + time | `get_room_suggestions` | Building, capacity, floor from config |
| 6 | Create | `create_meeting` | Check whether the connector adds a video link by default |
| 7 | Change | `update_meeting` | Attendees, rooms, body append/replace, series |
| 8 | Cancel | `cancel_meeting` | Show what is cancelled and wait for "delete it" |
| 9 | Out of office | `create_out_of_office` | Often creates two items: a busy block plus a FREE awareness invite |
| 10 | People | `search_people` | Show matches verbatim, never auto-pick |

## 2. People resolution

- A name -> name search. Show the returned list as is; ask when there is more than one match.
- A relationship ("my team", "my manager") -> the connector's relationship query, or the
  verified contact lists in config.
- A confirmed alias or email -> direct lookup. Never pass a name as an alias.
- Distribution lists: say that free/busy is not available for a list before adding one.
  External guests are added only when the user names them.

## 3. Out-of-office playbook

Config keys: `ooto.default_notify` (team lists for every absence), `ooto.multi_day_notify`
(added when the absence is 2+ working days), `ooto.backups` (ordered roles or names the user
supplies), `ooto.subject_format`, `ooto.body_template`.

1. Parse the absence: inclusive dates, all-day or partial, a neutral reason label
   (PTO / public holiday / travel). Never record health or personal detail.
2. List meetings in the range: offer to move or cancel the ones the user organizes, and to
   decline or notify for the ones they attend. Do not auto-decline.
3. Draft subject, all-day flag, dates (do not shift them; the service computes boundaries),
   attendees from config, body from the template with the backups.
4. Present, wait for "send it", token, write, read back both items.
5. Offer (do not do) the mail auto-reply.

## 4. Scheduling playbooks

- **"30 min with X and Y next week"**: resolve people -> suggested times within working hours ->
  top 3 slots with verified day names -> draft create with the video link -> confirm.
- **"Room for 6 on Thursday at 2pm"**: room suggestions -> present name, floor, capacity -> attach
  the room on create or update.
- **External meeting**: use the video link from `calendar.video_link` in location and body unless
  the user says otherwise. Propose concrete slots rather than a "planning call".
- **Recurring 1:1 or sync**: recurrence pattern plus an explicit end. Check whether the connector
  ignores rooms on series.
- **Move or cancel**: find the id, confirm which meeting, then update or cancel (destructive: confirm first).

## 5. Troubleshooting

| # | Symptom | Fix |
|---|---------|-----|
| 1 | Missing required field | Read the tool schema; some connectors need the user email on every call |
| 2 | Not authorized | Session expired: the user runs `<sso-login>`; agents cannot complete an interactive login |
| 3 | Rate limited | Wait, then retry once |
| 4 | Hook blocked the write | Expected without approval: get "send it", write the token, retry within its validity window |

---
date: 2026-07-29
type: skill-rules
skill: inbox-triage
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Comm Triage Skill Rules

Hard rules loaded before every comm triage execution (SOS Step 4, IT, iris delegation).
Without them, an expired question can surface as a false action item in the SOS quadrant.

## 1. Staleness Gate (MANDATORY: applies to ALL thread replies from get_unreads)

### Detection

Every thread reply from `get_unreads` must be age-checked before classification:

```python
from datetime import datetime, timezone, timedelta
reply_ts = datetime.fromtimestamp(float(ts), tz=timezone.utc)
age = datetime.now(timezone.utc) - reply_ts
is_stale = age > timedelta(hours=48)
```

### Resolution Verification (for stale items)

If `is_stale == True`, run ALL of these before classifying:

| # | Check | Tool | What proves resolution |
|---|-------|------|----------------------|
| 1 | Channel recent activity | `get_messages(channel, limit=5, includeThreadReplies=false)` | Topic superseded by newer posts |
| 2 | Thread newer replies | `get_thread(channel, threadTs)` | Someone answered the question |
| 3 | Own activity in thread | Check if <alias> replied or reacted after the stale message | Already acknowledged |
| 4 | Related channel progress | If the thread topic relates to a project (executive briefing, Customer B, etc.), check if project moved forward | Subsequent milestones delivered |

### Classification Output

| Age | Resolution Found | Classification | Quadrant Eligible |
|-----|-----------------|----------------|-------------------|
| <48h | - | Normal action item | Yes |
| >48h | Yes (checks 1-4) | 🟢 Resolved (informational) | No |
| >48h | No resolution found | ⚠️ Stale: verify with user | Yes (Q3 max) |
| >7 days | No resolution found | ⚠️ Stale: likely dead thread | No (present as FYI only) |

### Anti-Pattern: Presenting Stale Threads as Urgent

**NEVER** place a >48h unresolved thread reply in Q1 (DO) or Q2 (SCHEDULE) without resolution verification.
If resolution verification was not performed, the item MUST go in Q3 at most, with a `⚠️ unverified` tag.

## 2. Channel Context Principle

A single `get_unreads` reply is NEVER sufficient context for action item classification.
The reply exists in a conversation. Before classifying:

- **Who is it from?** (stakeholder tier: key customer > manager > team > other)
- **What was the parent message about?** (your post? someone else's?)
- **Has the channel moved past this topic?** (newer messages on the same subject)
- **Is there a deadline associated?** (meeting time, review window, etc.)

If the associated deadline has PASSED (e.g., "does this meeting time today work?" and "today" was 8 days ago), the item is EXPIRED, not actionable.

## 3. Expired Deadline Detection

When a thread reply contains temporal language:
- "today", "tomorrow", "this week", "this afternoon"
- Specific dates or times
- Meeting references with times

**Calculate the absolute date** of the temporal reference from the message timestamp.
If that date has passed: the item is EXPIRED. Mark as 🟢 Resolved (deadline passed).

Example:
- Message ts: <day D> 15:05 → "Does the check-in meeting time today work?"
- "Today" = day D. Current date = D + 8. Deadline expired 8 days ago.
- Classification: 🟢 Resolved (expired deadline, not actionable)

## 4. Why these rules exist

An old question whose deadline had passed was presented as an open action. Rules 1-3 add the age check, the channel-context check and the expired-deadline check.

## 5. DM Reply Verification (MANDATORY)

When `get_unread_counts` surfaces a DM as "unread":

1. **ALWAYS fetch the channel history** (`get_messages(channel, limit=3)`): not just the inbound message
2. **Check if the MOST RECENT message is from <alias>**: if yes, the DM is ALREADY RESPONDED TO
3. **Only classify as "needs response" if the last message is NOT from <alias>**

This is non-negotiable. The "unread" flag in chat is unreliable: it often persists after the user has replied on another device (mobile, web). The only source of truth for "has the user replied?" is the actual message history.

**Anti-pattern**: Fetching a DM, seeing the inbound message, and classifying as "needs response" WITHOUT scrolling up to check if the user already replied AFTER it.

**Why**: the unread flag can persist after a reply from another device, so a reply that already happened can look open. Only the message history is the source of truth.


## 6. Timezone Conversion (MANDATORY: all chat timestamps are UTC)

Before making ANY claim about message recency ("5 minutes ago", "just now", "2 hours old"):

```python
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
LOCAL = ZoneInfo(cfg('identity.timezone'))  # handles summer/winter time

# Convert chat UTC timestamp to local
utc_time = datetime.fromtimestamp(float(chat_ts), tz=timezone.utc)
local_time = utc_time.astimezone(LOCAL)
```

**Rules:**
- chat `timestamp` fields (e.g., `"2026-01-15T11:30:10.263Z"`) are ALWAYS UTC
- Calendar events from mail are usually local time; check the offset the connector returns
- The `Current time:` in the context entry carries its own offset
- NEVER compare a chat timestamp with the current time before converting both to the same zone (use zoneinfo, never a hardcoded offset)
- NEVER state "X was sent Y minutes ago" without first converting both to the same timezone

**Quick check**: If chat shows "11:30Z" and current time shows "13:35+02:00", the message is 5 minutes old, NOT 2 hours old.

**Why**: a UTC timestamp read as local time makes a five-minute-old message look two hours old, and a future meeting look past.

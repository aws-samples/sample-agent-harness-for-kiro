---
name: sticky-notes
description: 'Zero-friction thought capture. Use when: ''sticky:'', ''S:'', ''jot:'', ''stick that'', ''note that down'', ''pin that'', ''quick note:'', ''stickies?'', ''close sticky'', ''promote sticky''. Captures thoughts to Stickies the task list list. No classification, no dates, no friction.'
metadata:
  agent: zeus
  pipeline: zeus
  triggers:
  - 'sticky: {text}'
  - 'S: {text}'
  - 'jot: {text}'
  - stick that
  - note that down
  - jot that
  - pin that
  - 'quick note: {text}'
  - 'remember: {text}'
  - stickies?
  - what are my stickies?
  - close sticky
  - promote sticky
  - 'done: {text}'
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Sticky Notes: Zero-Friction Capture

## Purpose
Replace physical sticky notes with a digital equivalent that has the same properties:
zero friction, no classification, ambient visibility, natural decay.

## Storage
the task list list: **Stickies**
- List ID: `<list-id>`
- Title-only items. No due dates. No importance. Body optional.
- Syncs to mail, the task list app, mobile.

## Sticky Types

Two types share the Stickies list and the same zero-friction capture. The prefix decides the type.

### Regular sticky (default)
Any trigger phrase with no `weekly-update:`/`EA:` prefix. A thought to remember. Lifecycle + decay as below. Surfaced in SOS/EOS sticky review.

### weekly update sticky (accomplishment seed for the weekly weekly update / WR)
Trigger: `weekly-update: {text}` or `EA: {text}`. A pre-seeded accomplishment for the weekly weekly update update.
- **Routing**: same Stickies the task list list, but the title MUST start with `weekly-update: `.
- **Body (MANDATORY)**: (1) full context of what was accomplished, (2) evidence (emails, decks, commits, customer names), (3) impact dimensions tag(s), (4) framing notes. Richer than a regular sticky: it must survive to become an weekly update bullet weeks later.
- **Confirmation format**: `🦅 weekly update seed: "{text}": [impact dimensions]` (not the 📌 line).
- **Lifecycle**: WR Step 0 reads all open `weekly-update:` stickies as seed accomplishments; consumed ones auto-close after the weekly update is posted. If WR does not run, they persist like normal stickies.
- **Do NOT run the 3-source live search** for weekly-update stickies (they are self-authored accomplishments). DO run the brain cross-ref for verified people/project wikilinks.
- Golden source of this rule: steering `rules.md` "weekly update Stickies" section. This skill documents it so both types live in one place.

## Commands

### Create
User says any trigger phrase. Agent immediately creates in Stickies list.
Response: `📌 Sticky: "{text}": refs: [[verified-person]], [[verified-project]]`. One line with verified cross-refs, then continue conversation.

**Post-capture enrichment is MANDATORY:**
1. Create the task list item (zero friction)
2. Run brain cross-ref: check people/ files exist, check projects/ files exist, check meeting notes
3. Present ONLY verified refs (files that actually exist in the vault)
4. If no refs found, say: `📌 Sticky: "{text}"` (no refs. That's honest)
5. NEVER fabricate a [[wikilink]]: if you haven't confirmed the file exists, don't link it

### List
User says "stickies?" or "what are my stickies?"
Agent pulls all open items from Stickies list, shows with age.

### Close
User says "close sticky: {text}" or "done: {text}"
Agent finds matching item by title substring, marks complete.

### Promote
User says "promote sticky to {list_name}"
Agent moves item to named list (an account action-items list, the harness backlog, etc.), marks sticky complete.

### Bulk close
User says "clear stale stickies" or "close all old stickies"
Agent marks complete all items >14d old.

## Lifecycle

```
Created ──→ Active (<7d)
         ──→ Stale (7-14d): flagged in SOS
         ──→ Decayed (>14d): SOS prompts "promote or close?"
         ──→ Promoted (moved to formal list)
         ──→ Closed (marked complete)
```

## SOS Integration
After Eisenhower quadrant, before day-of-week conditionals:
- 0 stickies: skip entirely
- Active only: `📌 Stickies: N active`
- Stale present: show titles + age
- Decayed present: prompt "promote or close?" with list

## EOS Integration
After Backlog Reconciliation:
- Cross-reference session work (git, email, chat) against open stickies
- Auto-propose closure for matches
- Show count for unmatched
- Skip if zero stickies

## Brain Sync Integration
Automatic: the Stickies list appears in:
- `brain/knowledgebases/task-radar.md` (count table row)
- `knowledgebases/task-radar.md` (items with brain cross-refs)

## Disambiguation
- **Date present** ("remind me Tuesday: X") → Route to Reminder, not Sticky
- **Project-specific** ("add to the harness backlog: X") → Route to the task list list directly
- **Formal task** ("create task: X in the task tracker") → Route to the task tracker
- **Next-session** ("do this next session: X") → Route to Deferred Task
- **No date, no project, just a thought** → Sticky

## Design Principles
1. **Zero friction**: no YAML, no file, no list selection, no classification
2. **Ephemeral by default**: stickies aren't tasks until promoted
3. **Non-annoying**: silent unless stale/decayed, never in the main quadrant
4. **Natural decay**: old stickies get flagged, not preserved forever
5. **One-line confirmation**: never interrupt the conversation flow
6. **Auto-card creation**: if a sticky mentions a person/project without a brain card, research and create a stub card automatically (see below)

## Auto-Card Creation (Enrichment Flow)

When `write_stickies_pulse()` runs or when a sticky is surfaced in SOS:

1. **Detect entity gaps**: For each person/project mentioned in the sticky that does NOT have a people/project card:
   - Search email (from/to that person, recent 30d)
   - Search chat (messages from that username)
   - Search meeting notes (attendee lists mentioning that name)
2. **Create stub card** if sufficient evidence exists (at least 2 sources confirm the person/project):
   - People: name, alias, email, side (aws/customer), company, role, key projects, engagement history
   - Projects: name, status, participants, key dates
3. **Ask if unclear**: If name is ambiguous or insufficient data found after exhaustive search, ask the user before creating
4. **Never skip research**: A sticky mentioning a name is a signal. Always investigate before concluding "not found."

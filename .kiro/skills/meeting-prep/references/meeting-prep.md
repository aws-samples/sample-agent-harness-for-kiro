---
date: 2026-03-24
type: workflow
acronym: MP
base_prompt: prompts/mp.md
tags:
- type/workflow
- status/active
agents:
  primary: hermes
  pipeline:
  - hermes
pii: none
tier: daily-ops
needs:
- mail-calendar
- chat
- docs-store
description: Meeting brief with attendee coverage check, prior-meeting search and approval-gated retroactive notes.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Meeting Preparation -- the harness (MP)

> Base: Read and execute `prompts/mp.md` first, then apply the additions below.

## Trigger
Manual or the scheduler daemon (30 min before meeting).

## Agent Routing

**Primary researcher: hermes** (Messenger of the gods. Deep research across brain vault, the docs store, chat, internal docs)

```
hermes (research + compile context) → [calliope (if follow-up email needed after meeting)]
```

- **hermes** handles: brain search (people cards, project cards, meeting notes), the docs store doc retrieval, chat thread history, wiki search
- **Local research assistant (optional)**: Before file-based grep, run `python3 -c "from utils.local_research_index import search, entities, graph; ..."` for full-text + entity + graph lookup over your pre-indexed brain. Use for: attendee entity resolution, topic context, relationship discovery between entities. Falls back gracefully if the index is unavailable.
- **Local research assistant deep research (optional, for high-priority meetings)**: If meeting has external attendees or unfamiliar topic, run:
  ```
  local_rag_research(topic="{meeting subject} {attendee names}", output_format="brief", sources="internal")
  ```
  This produces a pre-built context brief in ~60s with citations from meeting notes, project cards, and email threads. Auto-saved to docs/research/ for reference during the call.
- If meeting prep reveals a follow-up email is needed: delegate to calliope for drafting
- **zeus** orchestrates but does NOT research: delegates to hermes for context gathering

If running as zeus: `use_subagent(agent_name="hermes", query="meeting prep for: {meeting_title}, attendees: {attendees}")`

## Additional Steps

### Additional: Read Calendar Event Details (MANDATORY)
Before any other research, read the full calendar event using the calendar connector's get-event tool:
- Extract ALL attendee emails (required + optional)
- Note the organizer
- Read the invite body for context, agenda, and prior thread history
- Store attendee emails for use in follow-up drafts

### Additional: Attendee Brain Coverage Check
For each attendee extracted from the calendar invite:
1. Search `people/` by name AND email (case-insensitive, check both fields)
2. If found: note the card path for context gathering in later steps
3. If NOT found (and not an internal colleague, per `cfg('calendar.internal_domains')`):
   a. Create stub card at `people/{firstname-lastname}.md`:
      - `name:` from invite, `aliases:` with display name, `email:` from invite
      - `company:` inferred from email domain (customer-a.example → Customer A; map real domains via `cfg('calendar.customer_domains')`)
      - `side:` infer from domain (an internal domain=internal, a domain in `calendar.customer_domains`=its account side, else=external)
      - `tags:` include `needs-enrichment`
      - Body: "Auto-discovered from meeting: {title} ({date})"
   b. Log: "📥 Created stub card for {name} ({email})"
4. Present summary: "N attendees, M already in brain, K new stubs created"

This uses the existing `_create_stub_person_card()` + `discover_people_from_email_recipients()` pattern from `utils/sync_brain.py`. People index updates on next brain sync.

This step exists because calendar_view only returns subject/time/status, NOT attendees. The invite body often contains the full email thread history which is critical context.

### Additional: Historical Calendar Search (MANDATORY for recurring/follow-up meetings)
Search calendar history for related past meetings with the same attendees or topic:
- Use the calendar connector's search/list tool for past date ranges (last 90 days)
- For each related past meeting, read its attendees with the connector's get-event tool
- Build a timeline: "We met with [contacts] on [dates] about [topics]"
- Cross-reference with engagement-tracker.md if available
- This catches calendar-only contacts (e.g. a customer architect who never emails/chats)

Filter results by subject keyword match to the upcoming meeting topic.

### Additional: Retroactive Meeting Note Creation
After the historical calendar search, check for gaps in meeting note coverage:
1. For each past meeting found in the calendar search above:
   a. Check if `meeting-notes/{date}-{slug}.md` already exists
   b. If exists: skip (already captured)
   c. If NOT exists: search email for "Meeting Summary" emails matching that date + subject
2. For each email match with substantive content (not just "no summary available"):
   a. Draft a retroactive meeting note: **present to user, do NOT auto-save**
   b. Use standard meeting-notes/ format:
      ```yaml
      ---
      date: {meeting date}
      type: meeting-note
      source: mp-retro
      tags: [type/meeting-note, source/mp-retro]
      pii: none
      ---
      ```
   c. Body: attendees, key points extracted from email thread, "Source: retroactive from email evidence"
3. Present: "Found N prior meetings, M already have notes, K retroactive notes drafted for review"

**APPROVAL GATE**: All retroactive notes are presented as drafts. Only save to `meeting-notes/` after user confirms each one.
**CAP**: Maximum 5 retroactive notes per MP run (most recent first). If >5 gaps found, report the count and offer to create more.

### Additional: Brain Search (extends base prompt context gathering)
- Search the harness brain (knowledgebases/) for project cards related to meeting topic
- Check people-index for attendee details (side, company, role, projects)
- For key external attendees, surface relationship intelligence from their people card:
  - `communication_style:` how they prefer to communicate
  - `values:` what they care about / what success looks like for them
  - `avoid:` topics or approaches to avoid
  - `influence_approach:` best way to influence their decisions
  - Present as: "**Working with [Name]:** prefers X, values Y, avoid Z"
- Search the docs store for related documents

### Additional: Create Meeting Note Skeleton
Generate `meeting-notes/YYYY-MM-DD-topic.md` from template with:
- Pre-populated invitees from calendar event (required + optional attendees with names and emails)
- Agenda items extracted from invite body (first 500 chars of body text)
- Entity and workstream auto-detected from meeting subject (using config/entities.yaml)
- Related prior notes: search meeting-notes/ for previous meetings with same attendees or topic, add [[wikilinks]]
- Related project cards: match meeting subject against projects/ cards, add [[wikilinks]]
- Location: room name or video link from calendar event

## Output
- `meeting-notes/YYYY-MM-DD-topic.md` (skeleton ready for the meeting)
- `docs/meeting-prep/YYYY-MM-DD-topic.md` (full prep brief: persisted locally)
- `docs/meeting-prep/YYYY-MM-DD-topic.html` (styled HTML brief: open in browser for quick reference)
- 1-page brief displayed in chat

### Save & Persist (MANDATORY)

After generating the prep brief, BEFORE sharing to chat:

1. **Save prep locally** (markdown):
   ```
   docs/meeting-prep/YYYY-MM-DD-{slug}.md
   ```
   Contains the full prep output (context, pricing, questions, attendees, links).
   Create `docs/meeting-prep/` directory if it doesn't exist.

2. **Generate HTML brief** (MANDATORY):
   ```
   docs/meeting-prep/YYYY-MM-DD-{slug}.html
   ```
   Styled single-page HTML with:
   - brand accent colour from `cfg('brand.accent')`, card-based layout
   - Hero metrics grid (key numbers at a glance)
   - Agenda table with time allocations and leads
   - Talking points in blue callout boxes
   - Attendee table, timeline, open items with status dots
   - Footer: "Generated by harness MP workflow | {date}"
   Reference: any earlier meeting-prep HTML of yours under `docs/` for style.

3. **Ensure meeting note skeleton exists** (from step above):
   ```
   meeting-notes/YYYY-MM-DD-{slug}.md
   ```
   Must include `prep_file: "[[docs/meeting-prep/YYYY-MM-DD-{slug}]]"` in front matter.

4. **Git commit all files**:
   ```bash
   git add docs/meeting-prep/ meeting-notes/YYYY-MM-DD-{slug}.md
   git commit -m "docs(MP): meeting prep. {topic}"
   ```

4. **Then share to chat** (the prep is now persisted regardless of chat retention).

**Why**: Prep shared only to chat is unfindable by brain search. Local save ensures future sessions can find prior work without chat file search.

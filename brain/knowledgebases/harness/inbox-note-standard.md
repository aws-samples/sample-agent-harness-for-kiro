---
date: 2026-03-20
modified: 2026-05-05
type: standard
tags:
  - type/standard
  - scope/all-projects
  - status/active
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Inbox Note Standard

Every file placed in a project's `inbox/` directory must follow this format. This ensures traceability from request to completion.

## Required YAML Front Matter

```yaml
---
date: YYYY-MM-DD
type: task|draft-email|reference|meeting-doc|research|bug|feature-request
status: open|in-progress|blocked|done
requestor: self|{name}|{automation}
priority: high|normal|low
project: {project-name}
blocked_on: (required if status: blocked)
completed_date: (filled when status changes to done)
completion_note: (required when done -- what was the outcome?)
tags:
  - project/{name}
  - type/{type}
  - status/{status}
---
```

## Field Definitions

| Field | Required | Description |
|-------|----------|-------------|
| `date` | Yes | Date the item was created/received |
| `type` | Yes | What kind of item this is |
| `status` | Yes | Current state. Must be kept current. |
| `requestor` | Yes | Who originated this. `self` if you created it. Name or alias if someone else asked. |
| `priority` | Yes | Triage priority. Default: `normal` |
| `project` | No | Which project this relates to (if known) |
| `blocked_on` | If blocked | What is preventing progress |
| `completed_date` | When done | ISO date when the item was resolved |
| `completion_note` | When done | 1-3 sentences: what was done, what was the outcome, any follow-ups |

## Lifecycle

```
1. CREATED    → status: open, requestor set, priority set
2. IN PROGRESS → status: in-progress (optional, for multi-day items)
3. BLOCKED    → status: blocked, blocked_on filled
4. DONE       → status: done, completed_date + completion_note filled
5. ARCHIVED   → move to inbox/archive/ (file unchanged, completion_note preserved)
```

## Completion Notes

When closing an item, always fill `completion_note:` before archiving. This is the traceable record of what happened.

Good completion notes:
```yaml
completion_note: "Sent email to the requester with 3 model recommendations. Draft reviewed against communication standards. Tracked in To-Do as complete."
completion_note: "Triaged 16 tracker tasks into correct sections. 4 moved to Complete, 3 to In Progress, 9 remain in Scope."
completion_note: "Deferred -- superseded by new requirements from the project lead. See inbox/2026-03-25-revised-goals.md."
```

Bad completion notes:
```yaml
completion_note: "Done"
completion_note: ""
```

## File Naming

```
YYYY-MM-DD-{short-description}.md
```

Examples:
- `2026-03-20-haiku-replacement-research.md`
- `2026-03-20-webhook-pitfalls-note.md`
- `2026-03-20-draft-email-model-recommendations.md` (name by role or topic, never by person)

## Type Reference

| Type | Use When |
|------|----------|
| `task` | Action item that needs doing |
| `draft-email` | Email draft pending review/send |
| `reference` | Document to file in knowledgebases/ |
| `meeting-doc` | Meeting notes/recording to process |
| `research` | Research request or findings to review |
| `bug` | Bug report or issue to investigate |
| `feature-request` | Enhancement proposal |

## Related

- [[frontmatter-contract]]

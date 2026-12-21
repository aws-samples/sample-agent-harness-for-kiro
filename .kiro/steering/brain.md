---
inclusion: always
type: steering
pii: none
tags:
  - type/steering
  - topic/brain
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Brain contract

The brain is the harness's markdown knowledge base (an Obsidian-compatible vault): `knowledgebases/`,
`people/`, `projects/`, `meeting-notes/`, `reports/`, `inbox/`, `goals/`, `history/`.

## 1. Required frontmatter (machine-enforced)
Every brain `.md` file carries YAML frontmatter with **`date`, `type`, `pii`, `tags`**.

```yaml
---
date: 2026-01-15
type: meeting-note        # knowledgebase | person | project | meeting-note | report | inbox | goal | ...
pii: none                 # none | low | high
tags:
  - type/meeting-note
  - project/example-project
---
```

- **`pii:` is mandatory and never waivable.** A missing or invalid value blocks the commit.
- `date`, `type` and `tags` are required too, unless the file declares `generated: true`
  (auto-regenerated pulse files) or `frontmatter_exempt: "<reason>"`. The exemption covers those
  churn fields only, never `pii`.
- **Born compliant**: write the full frontmatter when you create a file.
- **Edited compliant**: when you edit a card on request, bring its frontmatter up to standard in
  the same edit. Keep a conflicting older fact as a dated note, not a silent overwrite.
- Enforced by the frontmatter gate in the pre-commit hook; an audit mode lists the backlog.
- Why: protection is label-based and fails closed, so it never depends on a directory rule.

## 2. What `pii` means

| # | Value | Meaning | Where it may live |
|---|-------|---------|-------------------|
| 1 | `none` | No personal or customer data (method, standards, public facts, synthetic examples) | Tracked in git, shareable |
| 2 | `low` | Names, roles, work contact details, meeting attendance, routine engagement detail | Gitignored brain only; never committed, never in a public pack |
| 3 | `high` | Sensitive personal data, HR or performance content, transcripts, private contact details | Gitignored, excluded from search indexes and from any upload |

Rules:
- Label by content, not by directory. A file in a "safe" folder with a customer name is `low`.
- `low` and `high` files are blocked from commit; any bulk export dry-runs first and refuses
  files without a `pii:` label.
- Before bulk egress (backup to a cloud store, sharing a folder), classify by content and show a
  per-tier table for approval.
- File names never contain PII, whatever the label (name files by role or topic).
- Tracked files reference gitignored content by a role-named path, never by a person slug.

## 3. Optional trust and freshness fields (advisory)
Any card MAY carry these keys (aligned with the Open Knowledge Format idea of provenance). They
are validated for shape only and produce warnings, never blocks.

```yaml
generated: { by: zeus/<model>, at: 2026-01-15T09:00:00Z }     # who or what wrote it
verified:                                                     # who confirmed it
  - { by: human:<handle>, at: 2026-01-16T10:00:00Z }
status: stable            # draft | stable | deprecated (absent = stable)
stale_after: 2026-04-15T00:00:00Z
```

- Actor convention: `<agent>/<model>`, `human:<handle>`, `process:<name>`.
- Trust tier derived from `verified`: no key = unverified; only non-human actors =
  machine-confirmed; any `human:` actor = human-reviewed.
- A card is stale when now >= `stale_after`. Stale or unverified content is a starting point,
  never a source for external claims (see core rules, section 8).

## 4. Card conventions
- People cards: `side` (internal/external), `company`, `role` (only when a source states it;
  otherwise `role: not confirmed`), `projects`. Use `brain/templates/person.md` as the template.
- Project cards: `status`, `owner`, `last_activity`, `people`, `chat_channel`. Template:
  `brain/templates/project.md`. Sync code never writes into template files.
- Every `[[wikilink]]` you present must resolve to a file you have confirmed exists.
- Provenance on synced data: source, location, verified timestamp, freshness (CURRENT/RECENT/STALE).
- Curated files are never overwritten by sync; generated pulses are regenerated wholesale.

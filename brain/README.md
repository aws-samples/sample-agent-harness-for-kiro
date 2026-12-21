---
date: 2026-11-10
type: readme
pii: none
tags:
  - type/readme
  - scope/brain
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# The brain

The harness's long-term memory: a folder of Markdown notes with YAML frontmatter and
`[[wikilinks]]`. Open it in Obsidian (or any editor); agents read it with plain file tools and
`tools/brain_search.py`.

## Layout

| # | Folder | Holds | Written by |
|---|--------|-------|------------|
| 1 | `people/` | one card per person you work with | you, plus a sync that appends dated activity |
| 2 | `projects/` | one card per project or engagement | you, plus workflows that update status |
| 3 | `meeting-notes/` | one note per meeting | the meeting-prep and meeting-notes workflows |
| 4 | `knowledgebases/` | durable method, standards, runbooks, reference | you and the research loop (curated) |
| 5 | `inbox/` | unprocessed items, deferred tasks, requests | anything; triaged by the inbox workflow |
| 6 | `reports/` | generated reports (weekly, monthly, audits) | report workflows |
| 7 | `templates/` | starting points for each card type | copy, do not edit in place |
| 8 | `examples/` | one synthetic example per record type, and example pulses | read-only reference |

Start with [[index]] (the map of content) and [[frontmatter-contract]] (the rules every note follows).

## Rules that keep the brain safe
1. Every note carries `date`, `type`, `pii` and `tags` frontmatter. `pii:` is never optional.
2. `pii: low` and `pii: high` notes stay out of git and out of search results (see `.gitignore`
   and `tools/brain_search.py`).
3. Never put a person's name or a customer identifier in a filename that tracked files link to.
4. The brain is a starting point, not ground truth: verify perishable facts live before you cite them.
5. Generated files (pulses, indexes) say `generated: true` and are rebuilt, not edited.


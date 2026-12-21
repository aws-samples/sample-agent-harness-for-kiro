---
date: 2026-11-10
type: standard
pii: none
tags:
  - type/standard
  - scope/brain
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Frontmatter contract

Every Markdown note in the brain starts with YAML frontmatter. A pre-commit gate (or the kit test
`tests/test_brain_and_learning.py`) checks it.

## Required (every note)

| # | Field | Values | Why |
|---|-------|--------|-----|
| 1 | `date` | ISO date `YYYY-MM-DD` | when the note was created |
| 2 | `type` | a short noun: `reference`, `standard`, `runbook`, `lesson`, `person`, `project`, `meeting`, `pulse`, `inbox`, `report`, `moc`, `template`, `example` ... | routing and search filters |
| 3 | `pii` | `none`, `low` or `high` | the privacy model; **never optional** |
| 4 | `tags` | a list, for example `type/reference` | navigation |

`pii` meanings:
- `none`: no personal or customer data; may be committed and searched.
- `low`: names or work contacts; stays local (gitignored), excluded from search output and exports.
- `high`: sensitive personal data; stays local, never indexed, never exported.

A note without a valid `pii:` is treated as `high` (fail closed). Stamp `pii:` when you create the
file. Classify by content, not by folder: a generated pulse that lists names is `pii: low` even if
its writer usually emits `none`.

## Optional trust and freshness (OKF-aligned, advisory)

| # | Field | Shape | Meaning |
|---|-------|-------|---------|
| 1 | `generated` | `{by: <actor>, at: <ISO8601>}` | who or what wrote it |
| 2 | `verified` | list of `{by: <actor>, at: <ISO8601>}` | who confirmed it |
| 3 | `status` | `draft`, `stable`, `deprecated` | absent means stable |
| 4 | `stale_after` | ISO8601 | stale when now is past it |
| 5 | `verify_by` | ISO date or quarter | re-verify perishable claims by then |
| 6 | `generated: true` | boolean | a generated file (pulse, index): rebuild, do not edit |
| 7 | `sensitivity` | `public`, `internal`, `customer` | gate exports on this as well as `pii` |

Actor convention: `<agent>/<model>` (for example `zeus/claude`), `human:<alias>`,
`process:<name>`. Trust tier: no `verified` = unverified; non-human only = machine-confirmed; any
`human:` entry = human-reviewed.

## Filenames
- `YYYY-MM-DD-<topic>.md` for dated notes; `<topic>.md` for durable ones.
- Name by role or topic, never by a person or customer, for anything a tracked file links to.

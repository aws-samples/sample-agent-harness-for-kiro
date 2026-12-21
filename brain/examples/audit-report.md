---
date: 2026-01-15
type: audit-report
pii: none
example: true
mode: read-only
scope: hooks and workflows
tags:
  - type/example
  - record/audit
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Read-only audit: hooks and workflows

Report-only: the audit changes nothing. Every finding cites `file:line`.

## How real is it? (legend)
| Label | Meaning |
|-------|---------|
| CODE | enforced on the main branch |
| BRANCH | implemented but unmerged |
| PROSE | described in docs only |
| MISSING | not found anywhere |

## Finding classes
| Class | Meaning |
|-------|---------|
| MISMATCH | a doc or CLI flag disagrees with the code that dispatches it |
| ORPHANED | code exists but nothing calls it |
| DEAD | code is called but can never do anything (always returns early) |
| MISSING | a referenced file or function does not exist |

## Findings
| # | Question | Label | Class | Evidence |
|---|----------|-------|-------|----------|
| 1 | Does the date check block on a confirmed mismatch? | CODE | none | `hooks/date_check.py:117` |
| 2 | Is the weekly review run on a schedule? | PROSE | MISSING | the workflow doc names a job that is not registered |
| 3 | Is the consolidate step called? | CODE | ORPHANED | `learning/consolidate.py` has no caller outside tests |

## Next steps (proposals, human decides)
1. Register the weekly job or remove the claim from the doc.

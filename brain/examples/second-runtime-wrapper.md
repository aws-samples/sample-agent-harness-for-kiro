---
date: 2026-01-15
type: wrapper-spec
pii: none
example: true
runner: <second runtime>
runner_version: "<version>"
workflow: workflows/weekly-report.md
mode: full
parity: 0.9
data_freshness: "<ISO8601 of the newest input>"
tags:
  - type/example
  - record/wrapper
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Second-runtime wrapper: weekly report

Principle: the workflow `.md` file is the single source of truth. Any other agent runtime gets a
thin wrapper that reads the canonical workflow at run time; it never copies the steps.

## Data-source mapping
| # | Workflow step needs | Primary runtime tool | Second runtime tool | Mode if missing |
|---|---------------------|---------------------|---------------------|-----------------|
| 1 | calendar for the week | `<mail-calendar-mcp>` | the runtime's calendar connector | degraded |
| 2 | sent mail | `<mail-calendar-mcp>` | the runtime's mail connector | degraded |
| 3 | brain notes | file read | knowledge search over the synced brain | cached |

## Provenance block (every output carries it)
```yaml
runner: <second runtime>
workflow: workflows/weekly-report.md
generated_at: <ISO8601>
data_freshness: <ISO8601 of the newest input>
mode: full | degraded | cached
parity: 0.0-1.0   # share of workflow steps executed natively
```

## Alignment-spec variant
When the second runtime has its own native skill for the job, write an alignment spec instead:
map each phase of the native skill onto the canonical pipeline and list the gaps.

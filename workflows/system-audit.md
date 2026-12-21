---
agents:
  primary: hestia
  pipeline:
  - hestia
date: 2026-04-09
type: workflow
acronym: SA
aliases:
- system audit
- audit system
- health check deep
- full audit
tags:
- type/workflow
- project/zeus
- status/active
pii: none
tier: quality
needs: []
description: Deep system health check across seven categories.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# System Audit (SA)

Deep system health check. Runs 7 audit categories across data freshness, function health, MCP connectivity, config sync, cache health, hook wiring, and dependency chain. Reusable across projects.

## Trigger
- "SA", "system audit", "audit system", "health check deep", "full audit"

## Steps

### 1. Run the audit
```bash
python3 utils/system_audit.py
```

### 2. Review findings
- CRITICAL (🔴): Must fix now. Broken integrations, stale data >3 days, config drift
- WARNING (🟡): Fix soon: stale data 1-3 days, missing hooks, missing timestamps
- INFO (ℹ️): Awareness: disabled features, design decisions
- OK (🟢): Healthy

### 3. Triage critical findings
For each CRITICAL finding, determine:
- Is this a known issue with a tracking item?
- Can it be fixed in this session?
- Does it need a new backlog item?

### 4. Fix or defer
- Fix in-session if <15 min effort
- Create backlog item if >15 min
- Update the audit report with fix status

### 5. Re-run to verify
```bash
python3 utils/system_audit.py
```
Repeat until 0 CRITICAL findings.

## Audit Categories

| Category | What it checks | Example findings |
|----------|---------------|-----------------|
| data_freshness | `last_synced` in pulse files | "task-radar: 196h stale" |
| function_health | Import + smoke test all pull functions | "pull_tracker_comments: MISSING" |
| mcp_connectivity | MCP binaries exist | "mail-calendar-mcp: disabled" |
| config_sync | Golden source vs active config | "mcp.json: OUT OF SYNC" |
| cache_health | Cache files exist, fresh, valid JSON | "sp-team-cache.json: MISSING" |
| hook_wiring | Agents have required safety hooks | "athena: no safety hooks" |
| dependency_chain | Sync pipeline syntax + imports | "sync_state.py: MISSING" |

## Output
- Console: summary per category with critical/warning details
- Report: `knowledgebases/system-audit.md`

## Reusability
To use on another project:
1. Copy `utils/system_audit.py`
2. Update `AUDIT_CONFIG` dict with project-specific paths and functions
3. Run `python3 utils/system_audit.py`

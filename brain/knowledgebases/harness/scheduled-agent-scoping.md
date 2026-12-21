---
date: 2026-11-03
type: reference
pii: none
tags:
  - type/reference
  - topic/scheduled-agents
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Scheduled (cron) agent scoping: pattern

Unattended scheduled agent turns run with no human present and no blocking hook. Safety comes from
what the agent **can reach**. The table below was proven live on a Kiro Crew install (laptop and a
remote host).

## What is enforced on unattended turns (live-proven)

| # | Control | Enforced? | How it was proven |
|---|---------|-----------|-------------------|
| 1 | Agent `tools` / `allowedTools` allowlist | yes: unlisted tools do not exist for the job | probe job asked to post to chat and run shell: both unavailable |
| 2 | `toolsSettings.fs_write.allowedPaths` plus `fallbackAction: "deny"` | yes: writes outside the list are refused | probe write to `/tmp` and to `people/` denied; write to the declared inbox path allowed |
| 3 | `allowedPaths` WITHOUT `fallbackAction: "deny"` | **no**, advisory only | probe write to `/tmp` succeeded |
| 4 | Hooks of any kind | no: informational once the job is approved | probe showed a blocking hook did not stop the turn |

## The pattern
- One source of truth, for example `config/cron-agents.yaml`: one entry per scheduled agent listing
  its read tools, plus each write with a `why` and exact paths.
- A generator and a check (`--write | --check | --show <job>`) emit one agent per job, named
  `<orchestrator>-cron-<job>`: no shell, no subagents, no chat or mail tools, writes only to declared
  paths with `fallbackAction: "deny"`.
- A daily zero-LLM check fails if any scheduled job runs as anything other than its generated agent,
  or if a generated agent drifts from the source of truth.
- Prefer zero-LLM script jobs when no judgment is needed (for example a brain sync).
- To give a job a send capability: add the tool under `writes:` with a reason. Per-call checks
  (recipient, draft-first) still need a runtime-level gate, because hooks do not enforce here.

## Example job table

| # | Job | Runs as |
|---|-----|---------|
| 1 | brain-sync | zero-LLM script |
| 2 | docs-scanner | `orchestrator-cron-docs-scanner`: docs search/list/read, write `inbox/docs-scan-*.md` |
| 3 | memory-consolidate | `orchestrator-cron-memory-consolidate`: read-only, reports proposals |

Keep a backup of the previous scheduler store before you regenerate it.

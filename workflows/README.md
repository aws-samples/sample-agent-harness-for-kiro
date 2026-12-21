---
type: reference
pii: none
generated: true
tags:
  - type/reference
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Command reference (generated)

Generated from workflow frontmatter (`acronym`, `aliases`, `tier`, `needs`, `description`,
`base_prompt`). Do not edit by hand: change the workflow file and regenerate.

**Resolution order**: a workflow in this project -> a common prompt in `prompts/` -> "Unknown command".
A workflow with `base_prompt:` runs the base prompt first, then its own additions.

**Connectors** (`needs`): `chat`, `mail-calendar`, `ticketing` (the task or issue tracker), `docs-store`,
`enterprise-search`, and the public `ash` and `threat-modeling` servers (they ship disabled: enable and pin a version).
A missing connector degrades the command (the step reports SKIPPED); it never fakes data.

## 1. Session lifecycle

| # | Command | Workflow | Base prompt | Needs | What it does |
|---|---------|----------|-------------|-------|--------------|
| 1 | CC | `context-checkpoint.md` | `prompts/cc.md` | - | Checkpoint state before compaction: must-survive list, key ids, brain sync state. |
| 2 | EOS | `end-of-session.md` | - | ticketing, chat, mail-calendar | End of session: write the session note, commit your own files, review pending lessons, carry open commitments forward, leave a start prompt. |
| 3 | KO | `session-resume.md` | - | - | Resume a previous session by id: read its handoff, sanity-check against git, continue or ask. |
| 4 | QR | `quick-refresh.md` | - | mail-calendar, chat, ticketing | Mid-day refresh: light scan of mail, chat and the tracker for new asks, then an updated task list. |
| 5 | RESTORE | `workspace-restore.md` | - | - | Restore sessions after a restart: plan, preflight, local tabs, remote sessions, layout, verify. |
| 6 | RS | `restart.md` | `prompts/rs.md` | - | Restart prep: context-budget ordering, commit and push-verify by SHA, self-contained start prompt, go/no-go line. |
| 7 | SB | `sync-brain.md` | - | mail-calendar, chat, ticketing, docs-store | Refresh pulse notes from each connected source and flag a source that returned empty instead of failing. |
| 8 | SOS | `morning-briefing.md` | - | mail-calendar, chat, ticketing, docs-store | Start of session: pick up where the last session stopped, check sources, read today's calendar and new asks, present the task quadrant. |

## 2. Daily ops (connector-backed)

| # | Command | Workflow | Base prompt | Needs | What it does |
|---|---------|----------|-------------|-------|--------------|
| 1 | AP | `task-tracker-process.md` | - | ticketing | Task tracker hygiene: required fields, weekly health report, duplicate prevention. |
| 2 | AS | `task-tracker-sync.md` | - | ticketing | Brain <-> task tracker sync: propose-only creates, completion detection, fuzzy dedup. |
| 3 | IT | `inbox-triage.md` | - | mail-calendar, chat, docs-store | Triage incoming mail, chat and shared docs with staleness and already-replied checks. |
| 4 | MP | `meeting-prep.md` | `prompts/mp.md` | mail-calendar, chat, docs-store | Meeting brief with attendee coverage check, prior-meeting search and approval-gated retroactive notes. |
| 5 | SC | `chat-compose.md` | - | chat | Compose a structured chat post (blocks when the content is structured), draft-first. |
| 6 | TV | `task-verify.md` | - | ticketing, chat, mail-calendar | Verify task completion claims against chat, mail and git evidence. |
| 7 | WD | `web-discovery.md` | - | - | External web discovery of relevant developments, filed for triage. |
| 8 | WP | `weekly-planning.md` | - | ticketing, mail-calendar | Monday planning: week ahead, task review, goals. |
| 9 | WR | `weekly-report.md` | `prompts/rw.md` | chat, mail-calendar, ticketing | Evidence-backed weekly report: sourcing stage, coverage ledger, present-gate, captured edits feed learning. |

## 3. Quality gates and loops

| # | Command | Workflow | Base prompt | Needs | What it does |
|---|---------|----------|-------------|-------|--------------|
| 1 | DC | `disk-cleanup.md` | - | - | Disk health and cleanup: allowlist only, dry run first, archive before delete. |
| 2 | LN | `learn.md` | - | - | Observations -> instincts -> evolution proposals -> pruning. |
| 3 | LT | `learning-triage.md` | - | - | Triage learning discoveries into the backlog or skip with a reason. |
| 4 | PL | `polish-loop.md` | - | - | Scored review + fix loop with a reviewer council until every member clears the bar. |
| 5 | RC | `review-conclave.md` | - | - | Assemble the review conclave (socrates, aletheia, athena, hermes, themis) to challenge, fact-check, and gate a document or design. |
| 6 | RE-ENG | `retro-engineering-review.md` | - | - | Engineering review of learned-rule candidates before they enter the running system. |
| 7 | RL | `research-loop.md` | `prompts/re.md` | enterprise-search | Plan, gather, weight sources, citation gate, cross-verify, fact-check, distil to the brain. |
| 8 | SA | `system-audit.md` | - | - | Deep system health check across seven categories. |
| 9 | SL | `security-loop.md` | - | - | End-to-end share/blog readiness: scan + certify + stamp a package to be shared |
| 10 | VG | `verification-gate.md` | - | - | 10-gate ladder from built to live; wired and integrated are gates, not hopes. |
| 11 | XD | `experiment-design.md` | `prompts/xd.md` | - | Protocol, approval, execute, analyze, critique, report. |

## 4. Build and project

| # | Command | Workflow | Base prompt | Needs | What it does |
|---|---------|----------|-------------|-------|--------------|
| 1 | BB | `backlog-bash.md` | - | ticketing | Execute backlog items in rank order with task locks and interrupt checks. |
| 2 | BL | `blog-process.md` | - | ash, threat-modeling | Blog post from idea to publish, with a scored review loop, fact-check, figures, a companion repo and security scans. |
| 3 | BR | `backlog-refresh.md` | - | ticketing, mail-calendar | Pull the backlog from notes, inbox, tracker and task list, dedupe, rank and present it. |
| 4 | NPS | `project-startup.md` | - | - | Create a new project from scratch in a fixed sequence of steps. |
| 5 | PP | `presentation-builder.md` | - | docs-store | Build a deck: brief, approved outline, build (PowerPoint or HTML), Polish Loop review, verify. |
| 6 | PRDY | `present-ready.md` | - | docs-store | Ready-gate and publish an HTML deck; any FAIL refuses publish. |

## Execution rules

### Timeouts
Each workflow has a target and a maximum. On timeout, stop gracefully with partial results and say what was skipped.

| # | Workflow | Target | Max | On timeout |
|---|----------|--------|-----|------------|
| 1 | SOS | 5 min | 8 min | skip remaining sources, present with stale-data warnings |
| 2 | QR | 3 min | 5 min | skip accomplishment staging, present the quadrant |
| 3 | EOS | 10 min | 15 min | commit what is staged, skip enrichment |
| 4 | BR | 15 min | 20 min | present a partial backlog, list skipped sources |
| 5 | IT | 5 min | 8 min | commit processed items, skip remaining sources |
| 6 | SB | 5 min | 8 min | finish available sources, skip timed-out ones |

### Idempotency
- Running a workflow twice in a row produces the same result, not duplicate data.
- Meeting ingestion dedups on source id; pulse writes overwrite, never append.
- Task creation checks for an existing task with the same title first.
- Commits are content-hashed, so a no-op does not create an empty commit.

### EOS accomplishment fallback
If nothing was staged during the session, EOS captures accomplishments from `git log --since=<session start>`,
grouped by commit type.

## Adapters (employer-specific commands)

Some commands only make sense against one employer's internal systems. They are not shipped.
To add one, write an adapter skill under `.kiro/skills/<name>/` that wraps your system's MCP, and add a
workflow with `tier: adapter` so it appears here. Typical adapters:

| # | Adapter | Purpose |
|---|---------|---------|
| 1 | CRM activity logging | log customer activities and keep opportunities current in your CRM |
| 2 | Field-insight log authoring | create and publish entries in your org's insight log (the weekly and monthly reports read it) |
| 3 | Expense filing | file expense reports from receipts in mail or chat |
| 4 | HR portal | reviews, goals, training and contribution records in your HR system |
| 5 | Internal meeting booking | your employer's own meeting/room service (the generic path is the `calendar-scheduling` skill) |
| 6 | Builder metrics | engineering metrics dashboards for your org |
| 7 | Customer feature requests | track customer influence and feature requests against your product teams |
| 8 | Code forge API | issues and merge requests on your own code forge |

Synthetic example row: `| CRM | crm-activity.md | - | crm | Log this meeting as a customer activity (draft, confirm, write, read back) |`

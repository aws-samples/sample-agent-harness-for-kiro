---
date: 2026-03-23
type: workflow
acronym: WR
base_prompt: prompts/rw.md
tier: daily-ops
needs:
- chat
- mail-calendar
- ticketing
description: 'Evidence-backed weekly report: sourcing stage, coverage ledger, present-gate, captured edits feed learning.'
aliases:
- weekly report
- friday report
- WR
tags:
- type/workflow
- status/active
agents:
  primary: clio
  pipeline:
  - clio
  - aletheia
  - socrates
  - chiron
  - aletheia
  - themis
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Weekly report (WR)

An evidence-backed weekly update: what you delivered, for whom, with what result. The format
(sections, length, channel, impact dimensions) comes from `config/weekly-report.yaml`; the
mechanics below are what make it trustworthy.

## Trigger
"weekly report", "WR", "friday report".

## Resume protocol
If a draft for this week already exists (`tmp/weekly-draft-W{N}.txt` or a pipeline artifact),
re-read it and re-run the gates. Never treat "resume" as plain text editing, and never copy
attributions from a previous week: they are not ground truth.

## Agent routing (sequential, not parallel)
The orchestrator (zeus) does NOT draft. It runs each stage as a separate blocking call and passes
the previous stage's output into the next prompt:
1. **clio**: brain search, evidence gathering, dimension tagging, format assembly -> draft.
2. **aletheia (pass 1)**: verify dates, counts, attribution, service names, product claims.
3. **socrates**: adversarial challenge (filler, weak bullets, missing outcomes).
4. **chiron**: senior-peer lens (scope, independence, influence). Proposes upgrades only.
5. **aletheia (pass 2)**: re-verify every claim introduced by stages 3-4. This catches inflation
   (an "evaluation" upgraded to a "displacement").
6. **themis**: executive-readiness gate; show the BEFORE/AFTER score table.

## Step 0: sourcing stage (blocks drafting)
Build a deterministic source bundle before clio starts, and write it to `tmp/weekly-sources-W{N}.json`:
1. **Full calendar scan** for the week (every event, attendees verbatim).
2. **Person pre-resolution**: resolve every name to a people card (full name, role, side). Never
   write an alias inline in the body.
3. **All-folder mail scan** (inbox, sent, archive folders) for the week, plus `email_read` on every
   thread you cite (at least three, and every one that backs a bullet).
4. **Chat scan** of the configured channels and DMs.
5. **Field-insight log pull** for the week, if you keep one.
6. **Seed items**: open `weekly:` stickies and the session-captured accomplishments.
7. **Per-account sweep**: for each account in config, list every touch found above. This is the
   **coverage ledger**: every row ends with a HARD disposition (`included`, `merged into #n`,
   `excluded: <reason>`). A row without a disposition blocks drafting.
8. Record `outreach_allowed` (default false). A "help wanted / asks" section is a hard error
   unless the user asked for one this week.

## Filters before drafting
- **Zombie kill**: drop items whose last real activity is older than the week unless re-touched.
- **Personal items**: exclude personal and internal-tooling work unless config allows it.
- **Audience check**: write for the configured audience; no internal jargon for external readers.
- **Negative list** (never standalone bullets): attending a meeting, being CC'd, a tool launch you
  only use, a discussion you did not drive, routine admin.

## Tests applied to every bullet
- **Actor test**: was the user the primary actor? Filed it, delivered it, wrote it: include.
  Happened in a channel they are in, someone else drove it: exclude.
- **Role attribution**: if the user supported someone else, name the lead and use supporting
  verbs ("supported", "contributed architecture input"). Never "delivered" for someone else's work.
- **Outcome framing**: delivered vs planned. Infer tense from evidence (calendar, sent mail),
  never from a sticky or memory. An event happening today is not "delivered" until it happened.
- **Customer naming**: full name from a people card when a person is named; account per bullet.
  Search before flagging a name as unknown.
- **Source trace**: every bullet carries a source (mail thread, chat timestamp, file path, insight id).
  A bullet without one is removed.

## PRESENT-GATE (hard block)
Never show a draft until a deterministic checker has PASSED on the exact text:
1. Write the exact draft (footer included) to `tmp/weekly-draft-W{N}.txt`.
2. Run `python3 utils/verify_weekly.py tmp/weekly-draft-W{N}.txt`. It prints a table of checks
   (format, dates and day names, aliases in body, outreach section, attribution markers, source
   trace) and writes a posting token on PASS.
3. Append the output to the pipeline artifact under `## STAGE: pre_check`.
4. FAIL -> fix and re-run. Present only on PASS, with the verification table.

**One-shot post preflight**: before asking to post, run every post-time gate at once
(`python3 utils/weekly_postcheck.py <draft> --write-token`): artifact exists, each stage
recorded, enough threads read, checker token present, lint clean. Fix all FAIL rows in one pass.

**Hand-orchestration clause**: if you ran the stages by hand for any reason, the present-gate is
still mandatory. "I reviewed it manually" is the bypass this rule exists to stop.

## Approval gate
Present the final draft with the score table and the verification table. Post only on an explicit
"post it" / "send it", through the chat outbound hook (confirm token).

## After posting
1. Save the posted text to `reports/weekly/YYYY-WNN.md` (frontmatter with `pii:`).
2. **Capture tweaks for recursive learning**: diff the posted text against the clio draft stage in
   the artifact and write learned patterns (names tagged, tense corrected, account corrected,
   attribution added, outreach removed) to the retro review queue (`.kiro/retro/pending/`). The
   next instinct review surfaces them for approve/reject. This writes only to the queue.
3. Close the consumed `weekly:` stickies.

## Instinct review (before post, weekly)
Surface pending evolution proposals and learned-rule candidates for the human review gate. Only
approved items change skills or steering (critic-authority rule).

## Output
- `reports/weekly/YYYY-WNN.md`
- `tmp/weekly-pipeline-W{N}.md` (pipeline artifact: one `## STAGE:` section per stage)

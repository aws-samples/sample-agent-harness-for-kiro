---
date: 2026-03-24
type: reference
tags:
  - type/reference
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Common Prompts Library

Reusable, cross-project prompts. These are generic building blocks: any project can use them as-is or extend them with project-specific workflows.

## Available Prompts

Generated from prompt frontmatter and headings.

| # | Acronym | File | Name | Aliases |
|---|---------|------|------|---------|
| 1 | **AS** | `as.md` | ATX Status Check | atx status, transform status, check atx, atx progress |
| 2 | **AT** | `at.md` | Run ATX Transformation | run transform, atx run, run atx, transform code, code transformation |
| 3 | **BA** | `ba.md` | Build Autonomously (BA) | build autonomously, build it, go build, autonomous build |
| 4 | **BS** | `bs.md` | Deep multi-source brain search with provenance citations | brain search, deep search, what do we know, search brain, find in brain |
| 5 | **CC** | `cc.md` | Context Checkpoint (CC) | context checkpoint, save context, checkpoint, context getting full |
| 6 | **CR** | `cr.md` | Code Review (CR) | code review, audit code, review code, check quality |
| 7 | **DE** | `de.md` | Draft a customer email following communication standards | draft email, draft reply, write email, compose email, email draft |
| 8 | **DP** | `dp.md` | Dev Plan (Quick) (DP) | plan feature, quick plan, dev plan |
| 9 | **DR** | `dr.md` | Dev Roadmap (Comprehensive) (DR) | full dev plan, roadmap, development roadmap, thorough plan, build plan |
| 10 | **DV** | `dv.md` | Deployment Validation (DV) | validate deployment, check deployment, verify AWS, deployment audit |
| 11 | **EOS** | `eos.md` | End of Session (EOS) | snapshot, save state, capture state, end session, wrap up, end of day, wind down |
| 12 | **EXP** | `exp.md` | Experiment (@exp) | experiment, run experiment, A/B test, controlled test |
| 13 | **FA** | `fa.md` | Full Autonomy (FA) | proceed, full autonomy, build everything, just do it, execute all |
| 14 | **GA** | `ga.md` | Gap Analysis (GA) | gap analysis, project review, health check, audit project, what's missing, full review, project audit |
| 15 | **GE** | `ge.md` | Generate this week's weekly update from all brain sources | generate weekly-update, write weekly-update, weekly-update update, weekly weekly-update |
| 16 | **HO** | `ho.md` | Guide for switching to the right specialized agent when current agent cannot handle the request | handoff, switch agent, wrong agent, delegate |
| 17 | **KS** | `ks.md` | Kiro Sync (KS) | kiro sync, sync kiro, check kiro, align kiro |
| 18 | **MP** | `mp.md` | Meeting Prep (MP) | prep for meeting, meeting prep, prepare for, get ready for |
| 19 | **NP** | `np.md` | New Project Familiarization (NP) | get familiar, onboard, new project, explore project, learn this codebase |
| 20 | **PI** | `pi.md` | Project Inbox (PI) | project inbox, check inbox, inbox, what's in the inbox, triage inbox |
| 21 | **PII** | `pii.md` | PII Scan & Cleanse | pii, scan for pii, cleanse git history, pii check, clean pii |
| 22 | **PO** | `po.md` | Project Overview (PO) | describe this project, what is this, project overview, handoff doc |
| 23 | **QG** | `qg.md` | Run the pre-send quality gate checklist on an email draft | quality gate, pre-send check, email check, review email, check draft |
| 24 | **QR** | `qr.md` | Quick Refresh (QR) | quick refresh, refresh tasks, mid-day sync, task check |
| 25 | **QRL** | `qrl.md` | Quick Radar Lite (QRL) | harness lite, quick radar, just the quadrant, task view |
| 26 | **RCA** | `rca.md` | Root Cause Analysis (RCA) | rca, root cause, debug this, why is this broken, investigate bug |
| 27 | **RCU** | `rc.md` | Repo Cleanup (RCU) | cleanup, clean up, tidy, organize, repo health |
| 28 | **RE** | `re.md` | Deep Research (RE) | research, deep dive, investigate, look into, what do we know about |
| 29 | **RS** | `rs.md` | Restart (prepare for a machine / browser / session restart) |  |
| 30 | **RW** | `rw.md` | Report Writing (RW) | write report, report, compete report, technical report, document, write doc |
| 31 | **SD** | `sd.md` | Skill Designer (SD) |  |
| 32 | **SK** | `sk.md` | Skeptic Review | skeptic, challenge this, devil's advocate, question this, premortem, steelman, harden |
| 33 | **SOS** | `sos.md` | Start of Session (SOS) | good morning, start session, where were we, what's the state, session start |
| 34 | **SU** | `su.md` | Standup (SU) | standup, daily update, what did I do, daily status, status update |
| 35 | **TC** | `tc.md` | Create a task with dedup check across the task tracker, the task list, and backlog | task create, new task, create task, add task |
| 36 | **TD** | `td.md` | Create Transformation Definition | create TD, new TD, define transformation, build a TD, custom transformation |
| 37 | **THM** | `thm.md` | THM: threat model (any project) | threat model this, run a threat model, STRIDE this, what can go wrong, one-page |
| 38 | **TI** | `ti.md` | Run full inbox triage with 4-tier classification | triage inbox, inbox triage, what needs attention, check messages |
| 39 | **TR** | `tr.md` | Cross-system task review and audit across the task tracker, the task list, and backlog | task review, audit tasks, cross-system review, task audit |
| 40 | **WAR** | `war.md` | Well-Architected Review Prep (WAR) | war prep, well-architected review, war, prepare war |
| 41 | **XD** | `xd.md` | eXperiment Design | experiment design, design experiment, benchmark design, rigorous experiment, scientific benchmark |
| 42 | **crucible** | `crucible.md` | The Crucible (aka The Tribunal) | crucible, tribunal, experiment review, panel review, stress test protocol |
| 43 | **sl** | `sl.md` | Security Loop |  |

## How Resolution Works

When you say an acronym:
1. Your project's `workflows/README.md` is checked first (project-specific override)
2. If no project workflow exists, this common prompt runs as-is
3. If a project workflow has `base_prompt:` pointing here, the common prompt runs first, then the project adds its steps

## Extending a Common Prompt

See [WORKFLOW_TEMPLATE.md](WORKFLOW_TEMPLATE.md) for how to create a project workflow that extends a common prompt.

## Golden Source

These files are managed in `prompts/` and synced to `~/.kiro/prompts/`.
Edit the golden source here, then copy it to your Kiro prompts folder (`cp prompts/*.md ~/.kiro/prompts/`,
or bring your own sync tool; `ks.md` describes one).

Some prompts, workflows and skills name helper scripts that the starter does not ship.
`docs/DEPENDENCIES.md` lists every referenced `utils/`, `scripts/`, `tools/` and `learning/` path
as shipped, rewritten, or optional (bring your own).

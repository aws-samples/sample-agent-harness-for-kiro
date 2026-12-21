---
date: 2026-06-05
modified: 2026-11-10
type: reference
tags:
  - type/reference
  - scope/agents
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Agent orchestration matrix

How agents are composed into pipelines for each workflow: which agent does what, in what order,
and why.

## Pipeline architecture

```
ORCHESTRATION MODEL
  zeus (orchestrator)
    - drafting   -> calliope, clio, athena
    - research   -> hermes
    - triage     -> iris
    - tasks      -> hephaestus
    - review     -> socrates, themis, aletheia, chiron

POST-DRAFT PIPELINE (outbound communications)
  draft -> aletheia (facts) -> chiron (impact and strategy) -> sappho (humanize) -> themis (exec)
```

> **Humanizer default.** `sappho` (humanizer, AI-tell removal) is a default stage in every outbound
> communication loop. It runs after chiron and before themis and never changes facts, only voice.
> Skip it only for auto-generated internal digests. Rationale: readers do not believe text that
> sounds machine-written.
>
> **Two-sided voice gate.** sappho also enforces a professionalism floor (its sixth scored dimension).
> De-slopping must not drift into casual or amateur style (lowercase styling, slang, dropped
> punctuation). A draft must clear both gates: no AI tells, and proper capitalization, punctuation and
> register. Target: a sharp senior engineer who writes well. Standard: [[14_voice_standard]].
> Why: the floor keeps every de-slopped draft professional, so it never lands in lowercase slang.

## Communication workflows

| # | Workflow | Acronym | Drafter | Fact-check | Senior review | Humanize | Exec gate | Prior comms |
|---|----------|---------|---------|------------|---------------|----------|-----------|-------------|
| 1 | Chat compose | SC | calliope | aletheia (if factual) | chiron (if leadership) | sappho | skip | chat DM |
| 2 | Weekly report | WR | clio | aletheia | skip (internal) | sappho | themis | brain sources |
| 3 | Blog | BL | calliope | aletheia | chiron | sappho | socrates + themis | research |
| 4 | Presentation | PP | athena | aletheia (content) | skip (deck) | sappho (notes) | socrates eval | source docs |

## Non-communication workflows

| # | Workflow | Acronym | Primary agent | Subagents | Rationale |
|---|----------|---------|---------------|-----------|-----------|
| 1 | Morning briefing | SOS | zeus | none | multi-source assembly |
| 2 | End of session | EOS | zeus | none | state capture |
| 3 | Quick refresh | QR | zeus | none | task re-render |
| 4 | Meeting prep | MP | hermes | calliope for follow-ups | deep research |
| 5 | Inbox triage | IT | iris | none | classification |
| 6 | Backlog refresh | BR | hephaestus | none | task CRUD |
| 7 | Weekly planning | WP | zeus | none | strategy assembly |
| 8 | Dev roadmap | DR | athena | socrates (challenge) | design plus stress test |
| 9 | Code review | CR | socrates | none | adversarial review |
| 10 | Project startup | NPS | athena | prometheus | scaffold and build |
| 11 | Backlog bash | BB | zeus | prometheus (code) | execute items |

## Agent roles

### Drafters (produce content)
| # | Agent | Speciality | Used by |
|---|-------|-----------|---------|
| 1 | calliope | customer comms, email, blogs, docs | SC, BL |
| 2 | clio | reports, digests, structured updates | WR |
| 3 | athena | architectures, designs, presentations | PP, DR, NPS |

### Reviewers (evaluate content)
| # | Agent | Checks for | Triggered by |
|---|-------|-----------|-------------|
| 1 | aletheia | factual accuracy, deprecated services, pricing, dates | all comm workflows |
| 2 | chiron | impact and strategy framing | SC (leadership), BL |
| 3 | themis | executive readiness, word economy | WR, BL |
| 4 | socrates | assumptions, risks, edge cases, alternative views | DR, BL, PP |

### Researchers and operators
| # | Agent | Role | Used by |
|---|-------|------|---------|
| 1 | hermes | searches brain, docs store, chat, enterprise search, web | MP, research |
| 2 | zeus | orchestration, multi-source assembly | SOS, EOS, QR, WP, BB |
| 3 | iris | mail and chat classification | IT |
| 4 | hephaestus | task lists and backlog | BR |

## When to skip pipeline stages

| # | Condition | Skip |
|---|-----------|------|
| 1 | Internal-only audience (team chat, personal notes) | chiron |
| 2 | No factual claims (pure opinion, acknowledgement, social) | aletheia |
| 3 | Routine quick message (ack, thanks, scheduling) | chiron and themis |
| 4 | Auto-generated content (digest, pulse, index) | all review stages |
| 5 | Leadership audience | never skip themis |
| 6 | Customer-facing (any external recipient) | never skip aletheia |

## Subagent invocation patterns

```
use_subagent(agent_name="calliope", query="draft email to {recipient}: {context}")
use_subagent(agent_name="hermes",   query="meeting prep for: {title}, attendees: {list}")
use_subagent(agent_name="clio",     query="weekly report for week of {date}: {evidence}")
use_subagent(agent_name="aletheia", query="verify: {draft_text}")
use_subagent(agent_name="chiron",   query="review: {draft_text}")
use_subagent(agent_name="themis",   query="gate: {draft_text}")
use_subagent(agent_name="socrates", query="challenge: {design}")
```

### Pre-flight before a multi-stage subagent DAG (wedge guard)
The harness owns no DAG runtime: the platform subagent tool runs it, so there is no mid-run
checkpoint or partial output. Planning light is the defense. Before dispatching a multi-stage chain,
estimate wedge risk from agent weight, stage count and chaining. Two or more heavy serial stages is a
red flag: swap heavy agents for light ones, run independent stages in parallel, or split the DAG.
Why: a chain of heavy serial stages can run for over an hour with no partial output, so a light
plan keeps results coming.

## Brain partition summary

| # | Agent | Key brain access | Why |
|---|-------|-----------------|-----|
| 1 | calliope | communication standards, people cards | comm rules and relationships |
| 2 | clio | calendar, task pulses, goals | activity and report sources |
| 3 | aletheia | service references, verified distills | verified sources |
| 4 | hermes | the whole vault | deep research |
| 5 | athena | agent design standards, reference architectures | architectural patterns |
| 6 | socrates | design standards | frameworks to challenge against |
| 7 | themis | tone guide | executive perspective |
| 8 | iris | mail folder reference, people index | routing and contacts |

## Related
- [[agent-design-standards]]: how to build and review agents
- [[prior-comm-search-protocol]]: pre-draft communication search
- [[review-teams]]: named councils

---
type: reference
pii: none
tags:
  - type/reference
  - topic/weekly-report
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Weekly report rules

## 0. Pipeline execution proof (gate: blocks all output)
Write `tmp/weekly-pipeline-W{N}.md` with one section per stage, in order:
`## STAGE: preflight`, `clio-draft`, `aletheia-pass1`, `socrates`, `chiron`, `aletheia-pass2`,
`themis`, `pre_check`. Each section holds the stage's real output, not a summary. A missing
section blocks presentation.

### Skip conditions (binary, no judgment calls)
A stage may be skipped only when a listed condition is literally true (for example "no bullet
changed after socrates" lets aletheia-pass2 record `SKIPPED: no new claims`). Otherwise it runs.

### Orchestrator inline drafting = automatic failure
If the orchestrator writes bullets itself instead of delegating, discard the draft and restart
from the clio stage.
Why we learnt this: the review stages only add value when they see a draft they did not write.

## 1. Date verification (zero tolerance)
Every day + date pair is checked with a tool before it appears. Week numbers come from the ISO
calendar (`date +%V`), never from memory.

## 2. Source completeness (all checked before drafting)
Calendar, sent mail, received mail (all folders), chat channels and DMs, meeting notes, stickies,
session accomplishments, field-insight log. The coverage ledger lists every account in scope.
Why we learnt this: the biggest delivery of a week is easy to miss when one source is skipped.

## 3. Attribution (evidence only)
- Credit comes from evidence (who sent, who presented, who owns), never from inference.
- Put the customer name once, in the configured customer tag, not repeated inline.
- One account per bullet; split a bullet that covers two.

## 4. Outcome framing (plans vs deliveries)
Delivered = evidence it happened (sent mail, held meeting, merged change). Planned = a dated
future item. Never upgrade a plan to a delivery.

## 5. Posting protocol
Post through the outbound hook with the confirm token, after explicit approval. Re-run the
one-shot post preflight first.

## 6. Exhaustive search before flagging
Before writing "name unknown" or "surname needed", search people cards, the mail thread
(TO/CC/FROM), chat profiles and meeting attendees. A flag means you searched and found nothing.

## 7. Present-gate (binary)
`utils/verify_weekly.py` PASS on the exact text, recorded in the artifact, before the user sees
the draft. Applies even when the stages were run by hand.
Why we learnt this: reviewer agents do not own format and attribution rules; a deterministic
checker does.

## 8. Per-bullet source trace
Each bullet maps to at least one source line in the artifact (`bullet # -> source`). aletheia
pass 1 fails a bullet with no trace.

## 9. Alias pre-resolution
Resolve every person to a people card before drafting. Inline aliases or handles in the body are
a hard error; the configured tag format carries the name.

## 10. Non-customer categories
Internal enablement, community and tooling work go in their own configured section (or are
excluded), never mixed into customer bullets.

## Pre-presentation checklist
- [ ] Artifact has every stage section
- [ ] Present-gate PASS recorded
- [ ] Coverage ledger: every row has a disposition
- [ ] Every bullet: actor test, role attribution, source trace
- [ ] Day names verified, week number from the ISO calendar
- [ ] No asks section unless requested
- [ ] BEFORE/AFTER score table ready

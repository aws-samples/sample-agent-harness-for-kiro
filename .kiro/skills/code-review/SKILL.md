---
name: code-review
description: 'Evidence-first code review of a merge request, in absolute detail: deterministic facts first (scripts/cr_facts.py), then lens-by-lens review of every changed line, a full 10-gate VG table, Conventional-Comments findings with P0-P3 severity, and a READY / NOT-READY / NEEDS-HUMAN verdict that is evidence for a human, never an approval. Use when: ''review this MR'', ''code review'', ''CR this'', ''review MR N'', ''is this MR ready'', or as the mr-reviewer / channel-agent-reviewer-twin runbook.'
metadata:
  agent: mr-reviewer
  pipeline: cr_facts -> reviewer (lenses) -> socrates + aletheia/athena -> review_post validator -> human
  pii: none
  tags:
  - type/skill
  - topic/code-review
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# code-review: review a merge request in absolute detail

**Principle (owner rule):** the AI reviewer produces EVIDENCE and a verdict. It never approves,
merges, or writes the repo's approval command. A human approves. Determinism lives in tools (cr_facts, the
validator, CI, the repo's integrity gate), knowledge lives here, judgment stays with humans.

**"Absolute detail" means coverage, not volume.** Every changed, non-generated line is read and the
note says what was and was not covered. It does NOT mean 40 nits: findings are ranked and capped.

Rubric with every check, its source and its command: `references/rubric.md`.
VG-for-MRs definitions: `references/vg-for-mrs.md`. Comment format: `references/comments.md`.

## The verdict standard (Google eng-practices, recast for an AI that never approves)
- **READY** (for human approval): the MR definitely improves code health and no blocking finding
  remains. Imperfection alone is not a block, and nits never block.
- **NOT-READY**: at least one blocking finding (each with file:line and a Repro).
- **NEEDS-HUMAN**: ONLY for one of three questions, named in a
  `**Human needed:** H1|H2|H3: <the one question>` line:
  H1 conflicting designs (two accepted sources disagree), H2 a real choice between viable designs after
  a recorded research loop, H3 a dangerous action (deploy/AWS resources, IAM/auth/exposure, deletion,
  secrets, outbound messages, customer data leaving its home, changing the gates or approval rules).
  Everything else is crew work: finish the review, polish, re-review. "Hand build", "no frozen criteria",
  "agent-drafted criteria", "judge did not run" and "polish cap" are NOT human questions. Before
  NEEDS-HUMAN, do all work that does not depend on the answer (full review, polish to 0 blocking outside
  the question) and write a decision card: options, evidence, recommendation, what each answer does.

## Steps (in order; the validator enforces most of them)

### 0. Facts first (deterministic, never chosen by the model)
`python3 scripts/cr_facts.py <iid>` -> head SHA, size, change type (the repo's own classify_change),
protected paths (from the BASE branch), integrity reasons (the repo's own integrity_gate: deleted
tests, skip/xfail, vacuous asserts, fewer assertions), required lenses, new public symbols, new
dependencies, prompt-injection hits, deployable, code_changed. Pin a worktree at that SHA.
Independence check: never review an MR your own identity built. A twin's or same-model review counts
as ONE opinion; it never adds up to an approval.

### 1. Understand intent BEFORE reading anyone's summary (anti-anchoring)
Read the linked issue and its acceptance (EARS) criteria first, then the diff, then form findings.
Only after that read the MR description, a peer agent's note, the twin's note and CI comments. If you
cannot tell WHY the change exists, that is the first finding (a blocking `question`).

### 2. Read every changed file, in context
For each non-generated file: what changed, why, who calls it (`git grep`), whether it is wired.
Read the whole function/class around each hunk, not only the hunk. Big MR (cr_facts
`size.over_cap`): post a non-blocking split `suggestion`, then review in chunks (one pass per file
group, notes per chunk). Never post below 100% coverage: review in chunks across runs until every file is read.

### 3. Lenses (cr_facts decides which apply; each needs a finding or a "hunted for X, Y: none" line)
scope, correctness, tests, wiring, provenance-pii always; plus security, iac, dependencies,
governance, prompt-injection, ai-code when cr_facts requires them. Checklists: `references/rubric.md`.

### 4. Run the evidence yourself (never trust the author's numbers)
Re-run the CI test command in the worktree. Paste YOUR counts, never ones copied from the MR body.
Run the targeted tests and every test the MR names. Gate-touching MR: one mutation check (break the
new rule, show a test fails, restore). Report integrity reasons from cr_facts verbatim.

### 5. Full VG table (owner rule: every MR runs all 10 gates)
All 10 rows, always. Status `PASS | FAIL | N/A | PENDING-POST-MERGE`. PASS needs a typed evidence
token, N/A needs a reason naming what is absent. Gate 4 is never N/A when new public symbols exist,
gate 8 never N/A when code changed, and gates 9-10 are `PENDING-POST-MERGE` (with an owner) when
something deployable changed. Definitions: `references/vg-for-mrs.md`.

### 6. Second opinions (independent, on the DIFF, not on your summary)
socrates (premortem: how does this fail or get gamed by an agent?) plus aletheia (every factual claim
in the MR text and your draft) or athena (new module, seam, IaC). Save each output to
`tmp/<identity>/so-<iid>-<agent>.md` starting with `SHA <first 8>`. Critics advise, you decide.
No real second opinions -> the verdict cannot be READY.

### 7. Kill-first pass, then write the note
Try to refute every blocking finding before publishing. A P0/P1 with no Repro (failing input,
command, or quoted line proving the path) is downgraded to a `question`. Then write the note in the
format below and post ONLY through `scripts/review_post.py`, which refuses thin notes.

## Note format (the validator checks every section)
```
## For humans
**Verdict:** READY | NOT-READY | NEEDS-HUMAN  (reviewed at <sha8>, for human approval, not an approval)
**What it does:** <2 lines>
**Classification:** change type <t>, protected paths <list or none>, size <lines>/<files>, Ship/Show/Ask (informational) <class>
**Coverage:** reviewed N of N files (+ skimmed generated: <list>)
**Diff read:** <EVERY changed non-generated file: what changed, wired by whom>
**Acceptance:** 1. <criterion>: met / not met (evidence)
**Lenses:** - <lens>: <finding refs> or hunted for <x, y>: none
**VG:** | # | Gate | Status | Evidence | (10 rows)
**Evidence:** <your commands + counts>, Integrity: <cr_facts reasons or none>, Mutation check: <if a gate changed>
**Blocking:** 1. issue (blocking, P1): <path:line> <problem>. Repro: <...>. Fix: <...>   (or none)
**Non-blocking:** max 10, Conventional Comments labels   (or none)
**Second opinions:** socrates: <...> aletheia|athena: <...>   (or not run: <reason>, then never READY)
(posted by the user's agent <the channel agent|the channel agent-mate>)
```

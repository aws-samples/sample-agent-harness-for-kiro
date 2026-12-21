---
agents:
  primary: socrates
  pipeline:
  - socrates
  - hermes
  - aletheia
  - athena
  - themis
acronym: RC
name: Technical review
description: Assemble the review conclave (socrates, aletheia, athena, hermes, themis) to challenge, fact-check, and gate a document or design.
trigger: '@rc'
base_prompt: none
tags:
- type/workflow
- scope/quality-gate
pii: none
tier: quality
needs: []
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Technical review (@rc)

## Purpose

Assemble a permanent team of specialist agents to rigorously review a document, design, or process before sharing externally. The conclave catches factual errors, architectural gaps, process failures, and executive-readiness issues.

## The reviewers

| # | Agent | Role | Focus |
|---|-------|------|-------|
| 1 | socrates | Devil's Advocate / Premortem | What will go wrong? Gaps, ambiguities, failure modes |
| 2 | aletheia | Fact Checker | Verify all claims against source repos, docs, APIs |
| 3 | hermes | Research Verifier | Cross-reference against brain, the docs store, internal docs |
| 4 | athena | Architecture Reviewer | Structural soundness, completeness, anti-patterns |
| 5 | themis | Executive Gate | Ready for customer/leadership? Clear, actionable, professional |

## Execution Sequence

```
Phase 1: CHALLENGE (parallel)
├── socrates: premortem: find all failure modes
└── hermes: research: verify claims against authoritative sources

Phase 2: VERIFY (parallel, depends on Phase 1)
├── aletheia: fact-check: table of VERIFIED/INCORRECT/UNVERIFIED claims
└── athena: architecture review: PASS/CONCERN/FAIL per design area

Phase 3: GATE (sequential, depends on Phase 2)
└── themis: executive gate: PASS (avg ≥ 3.5) or FAIL with improvements
```

## How to Invoke

```
@rc <path-to-document-or-description>
```

Examples:
```
@rc docs/design-review-example.md
@rc "Review the workshop guide in docs/workshop-guide.md"
@rc projects/example-migration/docs/MANDATORY-PROCESS.md
```

## Steps

### Step 1: Identify the Target

Read the user's request to determine:
- Which document(s) to review
- What context is needed (related repos, source code, prior docs)
- What the document will be used for (workshop, customer, internal)

### Step 2: Run Phase 1 (Challenge + Research): PARALLEL

Dispatch to socrates and hermes simultaneously via subagent:

**socrates** prompt:
```
Run a PREMORTEM on [document]. Assume someone follows this exactly as written.
What will go wrong? Find: impossible steps, unstated assumptions, gaps in flow,
ambiguities, single points of failure, missing error handling, scale problems.
Output numbered findings with severity (CRITICAL/HIGH/MEDIUM/LOW).
```

**hermes** prompt:
```
Verify all references in [document] against authoritative sources.
Check: file paths exist, commands work, APIs are current, tools are available.
Output a verification table with source evidence.
```

### Step 3: Run Phase 2 (Fact-Check + Architecture): PARALLEL

Dispatch to aletheia and athena simultaneously:

**aletheia** prompt:
```
Fact-check every factual claim in [document] against [source repos/docs].
For each claim: VERIFIED (with evidence), UNVERIFIED, or INCORRECT (with correction).
Output a table.
```

**athena** prompt (review mode):
```
Review [document] for architectural soundness.
Check: completeness, data loss, state management, compatibility, anti-patterns.
Output PASS/CONCERN/FAIL per area with specific recommendations.
```

### Step 4: Run Phase 3 (Executive Gate): SEQUENTIAL

Dispatch to themis AFTER Phase 2 completes:

**themis** prompt:
```
Gate: [document]. Evaluate through the lens of a time-constrained technical leader.
Is this ready to share with [audience]? Score on 4 dimensions, provide top 3 improvements.
```

### Step 5: Synthesize Findings

Assemble all conclave outputs into a single verdict:

```markdown
## Review verdict: [Document Name]

### Summary
| Reviewer | Verdict | Critical Issues |
|----------|---------|-----------------|
| socrates | X CRIT, Y HIGH | [top issue] |
| hermes | N verified, M gaps | [top gap] |
| aletheia | X/Y correct, Z incorrect | [top error] |
| athena | N PASS, M CONCERN, P FAIL | [top concern] |
| themis | PASS/FAIL (score X.X) | [top improvement] |

### Must-Fix Before Sharing (CRITICAL + INCORRECT)
1. [item]
2. [item]

### Should-Fix (HIGH + CONCERN)
1. [item]
2. [item]

### Overall: READY / NOT READY / READY WITH FIXES
```

### Step 6: Present to User

Show the synthesized verdict. Ask: "Fix these and re-run conclave, or accept as-is?"

## When to Use

- Before sharing docs externally (customer, third party, public)
- Before running a process at a workshop
- After major document creation (DR, guide, playbook)
- Before deploying web reports or presentations
- When confidence in accuracy is critical

## When NOT to Use

- Internal scratch notes or brainstorming
- Git commit messages
- Quick chat replies
- Documents explicitly marked as draft/WIP

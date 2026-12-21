---
date: 2026-03-20
type: kiro-prompt
acronym: DP
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Dev Plan (Quick) (DP)

**Aliases**: plan feature, quick plan, dev plan

**Trigger**: `@dp` or say any alias above.

Use when starting a new feature or phase that needs a structured plan.

```
For {feature/phase} in {project}:
0. PRE-BUILD VERIFICATION (mandatory -- do not skip):
   a. Search: grep/code-search for function names, class names, key terms. Read matching files.
   b. Trace: For anything found -- is it imported? Called? Wired in? Classify: ACTIVE / ORPHANED / MISSING.
   c. Git history: `git log --all --oneline --grep="<keywords>"` + recent commits + session summaries.
   d. Verify still needed: cross-reference backlog completed section and the task list. If DONE, mark complete and stop.
   e. Map integration: list every file this task will touch, read each one, understand current state.
   f. Test baseline: run existing tests, record pass/fail before changes.
   Present findings before proceeding. If partially done, propose enhance vs rebuild.
1. Review requirements and design docs for this scope
2. Identify integration points with existing components
3. Present a phased plan with:
   - Clear tasks sized to <200 lines each
   - Dependencies between tasks
   - Testing strategy per task
   - Success criteria for each phase
4. Include architecture diagram (mermaid) if new components are introduced
5. Estimate complexity: small/medium/large per task
Present the plan, then wait for approval before building.
```

**IMPORTANT**: Always write the plan to `docs/{feature-name}-plan.md` before presenting. Plans exist as documents, not just chat messages.

---

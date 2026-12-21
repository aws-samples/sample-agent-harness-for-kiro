---
date: 2026-04-28
type: kiro-prompt
acronym: BA
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Build Autonomously (BA)

**Aliases**: build autonomously, build it, go build, autonomous build

**Trigger**: `@ba` or say any alias above.

Use when you have a clear set of tasks (backlog items, DR phases, feature list) and want autonomous execution with phase-level visibility and deployment gates.

```
Proceed and build autonomously. For each task:

1. PLAN: Capture all tasks in a TODO list before starting
2. BUILD: For each task:
   a. Implement the change
   b. Test it (unit test, integration test, or manual validation as appropriate)
   c. Validate it works correctly in the context of the whole system
   d. Iterate if needed: fix issues before moving on
   e. Update documentation if the change affects docs, READMEs, or brain files
   f. Commit and push to ALL remotes after each logical unit of work
   g. Check off the task in the TODO list
3. PHASE SUMMARY: Between phases (or groups of related tasks), print a brief summary:
   - What was completed in the last phase
   - What is coming in the next phase
   - Any issues encountered or decisions made
4. INTEGRATE: Ensure each change integrates properly with the existing system:
   - Wire new code into existing pipelines (brain sync, workflows, etc.)
   - Update cross-references (backlog, index files, routing tables)
   - Verify no regressions in dependent systems
5. ASK: If anything is critical, ambiguous, or could go wrong. Stop and ask
6. DEPLOY GATE: For live deployments (AWS, chat posts, email sends, production config):
   - Stop and present what will be deployed
   - Wait for explicit approval before proceeding
   - This includes: CloudFormation deploys, the scheduler daemon task creation,
     chat channel posts, email sends, and any irreversible external action

Do NOT:
- Skip testing to save time
- Leave TODO items unchecked
- Deploy to production without approval
- Silently skip steps that don't apply: mark them N/A with reason
```

---

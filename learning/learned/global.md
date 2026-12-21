---
date: 2026-11-10
type: learned
scope: global
pii: none
tags:
  - type/learned
  - scope/global
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Learned instincts (global)

Behavioral rules learned from sessions. Format: trigger -> Do / Don't, with confidence and
severity. The instinct-check hook surfaces the matching rule at the decision point. This is a
generalized seed: replace and extend it with rules your own loop earns. Never put names, IDs or
incident details in a rule; keep the lesson, drop the evidence.

## Customizations

_User-owned rules. The learning loop never modifies this section._

## Workflow Execution

### When executing a multi-step workflow
- **Do**: Read the workflow file and every file it chains to (base prompts, referenced steps) before starting, then make a TODO list with one item per step and mark each done or N/A with a reason.
- **Don't**: Improvise the workflow from memory or stop reading at the first file.
- **Confidence**: 0.9
- **Severity**: high

### When a workflow names a verification script or gate
- **Do**: Run the named tool as the gate; if it produces no output or no expected artifact, report that loudly as a failure.
- **Don't**: Substitute a manual approximation and claim the gate passed.
- **Confidence**: 0.9
- **Severity**: high

## Scheduling

### When about to state a day of the week for a date
- **Do**: Compute it with a tool (`date` or a one-line Python call) before writing it.
- **Don't**: Work out the weekday mentally or copy it from an earlier message.
- **Confidence**: 1.0
- **Severity**: high

## Communication

### When drafting a message to an external recipient
- **Do**: Create a draft, show it in chat, and wait for an explicit "send".
- **Don't**: Call a send or reply tool without explicit confirmation.
- **Confidence**: 1.0
- **Severity**: high

### When about to claim that something does not exist
- **Do**: Check at least two independent sources and say "I couldn't find X in A and B".
- **Don't**: State "there is no X" after one empty search.
- **Confidence**: 0.9
- **Severity**: medium

## Research

### When citing a perishable fact from the brain (price, Region, quota, feature status)
- **Do**: Re-verify it against the live primary source and note the date you checked.
- **Don't**: Reuse a brain note's figure in external content without re-verification.
- **Confidence**: 0.9
- **Severity**: high

## Deploy & Verification

### When about to report a change as done
- **Do**: Name the real caller that runs the new code and show live evidence that it ran.
- **Don't**: Treat "built and tested" as done when nothing in the running system calls it.
- **Confidence**: 0.9
- **Severity**: high

## Safety & Irreversible Actions

### When creating or changing an endpoint that other machines can reach
- **Do**: Require authentication at the gateway (IAM, Cognito or a JWT authorizer) by default, then verify an anonymous request is denied.
- **Don't**: Rely on an API key or a token check inside the handler as authentication.
- **Confidence**: 0.95
- **Severity**: high

## Auto-Learned

_Rules below were promoted by the learning loop after human approval (`python3 -m learning.loop promote --apply`)._

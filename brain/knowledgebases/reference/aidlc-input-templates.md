---
date: 2026-11-10
type: reference
pii: none
tags:
  - type/reference
  - topic/ai-dlc
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# AI-DLC input templates (link, not copy)

The AI-DLC (AI-Driven Development Lifecycle) workflow publishes input templates for a vision
document and a technical-environment document, with minimal examples and a quickstart. This kit
does not copy them: use the upstream repo at a pinned version so the templates do not drift.

- Upstream: https://github.com/awslabs/aidlc-workflows (check its LICENSE before you vendor anything)
- What to look for there: a vision-document guide, a technical-environment guide, minimal examples
  of each, and an inputs quickstart.

How the harness uses them: a workflow step asks for the two input documents before the first AI-DLC
stage, and a reviewer checks them against the guides.

---
type: directory
purpose: Modules of the chat assistant: research under a budget, evidence check, review loop and a draft-only chat adapter
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, type/readme]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Chat assistant modules

## Why this exists

These modules answer a chat ask by researching read-only, drafting, checking that every link in the draft appears in the run's own evidence, and queuing the result in the outbox for approval. The chat adapter has no send method, so the assistant can only post a draft. The pipeline is off by default and runs only when its config and environment switches are set.


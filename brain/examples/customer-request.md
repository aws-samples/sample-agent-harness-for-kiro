---
date: 2026-01-15
type: customer-request
pii: none
example: true
account: Example Corp
status: open
linked_feature_request: "[[feature-request-card]]"
requested_by: customer platform lead (role)
tags:
  - type/example
  - record/customer-request
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Request: per-tenant cost attribution for agent runs

## The ask (customer's words, paraphrased)
Example Corp wants each agent run tagged with the business unit that triggered it, so monthly
cost reports split by unit without manual work.

## What we checked
- Current docs for cost allocation tags and the agent runtime (dated 2026-01-14).
- Whether a workaround exists today: yes, partial (tag at the caller, aggregate in the billing export).

## Status
- Workaround shared with the customer on 2026-01-15.
- Feature request filed and mirrored in [[feature-request-card]].

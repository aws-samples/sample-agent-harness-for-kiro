---
date: 2026-01-15
type: verified-distill
pii: none
example: true
last_verified: 2026-01-15
verify_by: 2026-04-15
sources_tier: 1
tags:
  - type/example
  - record/verified-distill
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Verified distill: example managed agent runtime

| # | Claim | Source (tier 1) | Source date | Verdict |
|---|-------|-----------------|-------------|---------|
| 1 | Sessions can run for up to N hours | product docs page "Runtime quotas" | 2026-01-10 | VERIFIED-high |
| 2 | Available in Regions A, B, C | Regional services page | 2026-01-14 | VERIFIED-high, perishable |
| 3 | Supports bring-your-own framework | product FAQ | 2025-12-02 | VERIFIED-med |

Every row carries its source date. Re-verify everything by `verify_by`, and re-verify
perishable rows (Regions, quotas, prices) live before any customer-facing use.

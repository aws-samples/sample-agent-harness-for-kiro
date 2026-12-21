---
date: 2026-01-01
type: learned
scope: example
pii: none
tags:
  - type/learned
  - type/example
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Instinct file template

One section per category; one `###` block per instinct. The promote step owns the
`## Auto-Learned` section and re-renders it from fields; everything above it is curated and
round-trips byte for byte.

## Customizations

_User-owned rules. Never modified by the loop._

## Example Category

### When <the situation in which the rule applies>
- **Do**: <the behaviour to follow>
- **Don't**: <the behaviour to avoid>
- **Confidence**: 0.7
- **Severity**: medium

## Auto-Learned

_Rules below are promoted by the learning loop after human approval._

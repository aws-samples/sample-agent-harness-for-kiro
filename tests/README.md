---
type: directory
purpose: Pytest suite for the kit: gate behaviour, hooks contract, utilities, installer and preflight checks
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, type/readme]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Tests

## Why this exists

The suite checks that the gates block what they claim to block and that the utilities fail closed. It also checks the kit itself: the preflight tests in `test_review_preflight.py` compare security claims, the threat model and the outbound list against the code. Run it from the kit root with `python3 -m pytest -q -p no:cacheprovider tests`, or use `scripts/run-tests.sh` for a bounded run.


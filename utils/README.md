---
type: directory
purpose: Stdlib-only utilities: checks, linters, ledgers, fleet and session helpers used by hooks, workflows and tests
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, type/readme]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Utilities

## Why this exists

The modules here are small, stdlib-only building blocks for the harness. They include the verification gates (`vg.py`, `orphan_detector.py`, `headercheck.py`), text linters (`date_linter.py`, `slop_linter.py`, `prompt_lint.py`), the draft outbox and canary for the outbound gate, and the fleet, ledger and session helpers. The chat assistant modules are in `utils/assistant/`.


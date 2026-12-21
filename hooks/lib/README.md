---
type: directory
purpose: Shared code for the hooks: event adapter, confirm tokens, hold file, budget, scanning, relay and switches
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, type/readme]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Hook library

## Why this exists

The hook scripts in `hooks/` share one event adapter (`event.py`) so the event contract and exit-code rules live in one place. This directory also holds the outbound gate's building blocks: call-bound confirm tokens (`approval.py`, `approve.py`), the manual HOLD file, the daily budget, the destination allowlist and the self-integrity check. The scanner, shell parser, audit log, advisory relay, program launcher and expiring switches are here too.


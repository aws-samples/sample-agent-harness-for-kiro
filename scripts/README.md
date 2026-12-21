---
type: directory
purpose: Shell and Python helper scripts for tmux jobs, test runs, theme following and threat-model commands
status: active
date: 2026-12-20
pii: none
tags: [scope/scripts, type/readme]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Scripts

## Why this exists

These are command-line helpers rather than library code. `run-tests.sh` runs pytest with closed stdin and a wall-clock cap so a test run cannot hang a session. `remote_tmux.sh` and `remote_compute.sh` run long jobs in detached tmux sessions on the machine that owns the tmux. `theme_follow.py` mirrors the OS light or dark setting into a running terminal agent, and `thm` runs the threat-modeling commands from any directory.


---
type: directory
purpose: Example git hooks you can copy into a repo; not wired into the kit by default
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, type/readme]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Example hooks

## Why this exists

The kit's own hooks run inside the agent. These files are examples of plain git hooks you can copy into a repository by hand. `pre-commit-headercheck.sh` runs `utils/headercheck.py check --staged` and passes its exit code on, so a commit with a missing header block is refused. `pre-commit-frontmatter.sh` runs `utils/frontmatter_gate.py check --staged` and refuses a commit when a staged brain note has no valid front matter or a missing or invalid `pii` key; it lets exit 3 (nothing to check) through. Nothing in the kit installs these files for you.

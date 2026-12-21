#!/usr/bin/env bash
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
# Example git pre-commit hook: refuse a commit when a staged brain note has no valid
# front matter, or its pii key is missing or not "none".
#
# Install (from the repo that holds the kit's utils/ folder):
#   cp hooks/examples/pre-commit-frontmatter.sh .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
# Adjust the path to utils/frontmatter_gate.py if the kit lives in a sub-folder. Exit 3 means nothing was
# checked (no staged note under the brain dirs, or git unusable); this hook lets that through, while a
# CI step should treat it as not executed.
#
# ---
# type: code
# kind: example
# purpose: Example git pre-commit hook that runs frontmatter_gate on staged brain notes and refuses on violations
# status: active
# date: 2026-12-20
# pii: none
# tags: [scope/hooks, topic/commit-gate]
# ---
set -u
python3 utils/frontmatter_gate.py check --staged
rc=$?
if [ "$rc" -eq 3 ]; then exit 0; fi
exit "$rc"

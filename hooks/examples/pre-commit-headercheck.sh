#!/usr/bin/env bash
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
# Example git pre-commit hook: refuse a commit when a staged code file lacks its
# --- metadata block or its directory lacks a README with front matter.
#
# Install (from the repo that holds the kit's utils/ folder):
#   cp hooks/examples/pre-commit-headercheck.sh .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
# Adjust the path to utils/headercheck.py if the kit lives in a sub-folder.
#
# ---
# type: code
# kind: example
# purpose: Example git pre-commit hook that runs headercheck on staged files and passes its exit code on
# status: active
# date: 2026-12-20
# pii: none
# tags: [scope/hooks, topic/commit-gate]
# ---
set -u
python3 utils/headercheck.py check --staged
exit $?

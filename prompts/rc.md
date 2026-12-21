---
date: 2026-03-26
type: kiro-prompt
acronym: RCU
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Repo Cleanup (RCU)

> Renamed from RC: RC is the Review Conclave workflow, which wins in the resolution order.

**Aliases**: cleanup, clean up, tidy, organize, repo health

**Trigger**: `@rc` (file name kept) or `RCU` or say any alias above.

```
Audit and clean up {project}. Follow this procedure:

1. STRUCTURE CHECK
   - Compare directory layout against local_architecture.md standards
   - Flag: directories with >10 files, files with >200 lines
   - Flag: missing __init__.py in Python packages
   - Flag: files in wrong locations (scripts in root, docs outside docs/)

2. HYGIENE CHECK
   - .gitignore: compare against required patterns in rules.md
   - Secrets exposure: grep for API keys, tokens, passwords, hardcoded credentials
   - Dead imports: find unused imports across all Python files
   - Dead files: files not imported/referenced anywhere
   - TODO/FIXME/HACK markers: list all with file:line

3. DOCUMENTATION CHECK
   - README.md: exists, accurate, has setup instructions?
   - docs/ directory: architecture.md, deployment.md present?
   - Docstring coverage: % of public functions with docstrings
   - YAML front matter: all markdown files have it?

4. DEPENDENCY CHECK
   - pyproject.toml / requirements.txt: up to date?
   - Unused dependencies?
   - Missing dependencies (imported but not declared)?

5. TEST CHECK
   - Test coverage: which modules have tests, which don't?
   - Run existing tests: all passing?
   - Test naming convention: test_{module}.py?

6. GENERATE CLEANUP PLAN
   Present findings as a prioritized cleanup plan (similar to DR output):
   - Critical (security, broken): fix immediately
   - Important (structure, docs): fix this session
   - Nice-to-have (style, optimization): backlog

   For each item: file, issue, fix, effort (S/M/L).
   Wait for approval before executing.
```

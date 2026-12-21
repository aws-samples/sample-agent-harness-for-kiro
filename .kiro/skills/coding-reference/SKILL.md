---
name: coding-reference
description: 'Detailed coding, deployment, and development-workflow reference. Use when: writing Python code, structuring a project, deploying AWS resources, constructing tasks (8-step pattern), setting up a project, writing tests, tagging resources, troubleshooting build/credential errors, or needing code samples (credential refresh, error handling). The imperative rules live in steering rules.md; this skill holds the how-to detail and examples.'
metadata:
  agent: zeus
  pipeline: zeus
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Coding Reference (on-demand)

Reference material split out of `rules.md` to keep steering
lean. The **imperative rules** remain resident in `~/.kiro/steering/rules.md`;
this skill holds the detailed how-to, code samples, and reference tables.

## Execution
Read `references/coding-reference.md` for the full detail on:
- Python environment management, standards, and project structure
- AWS credential-refresh code patterns (bash + Python)
- Error-handling code pattern
- Logging standards, architecture diagrams
- AWS resource standards + required/lifecycle tags
- AWS runaway-prevention validation commands, code-review checklist, why each check matters
- Development workflow: 8-step task pattern, execution modes, quality gates,
  before-starting/during-dev checklists, dev-workflow patterns, before-cloud-deploy
- Project setup guide, testing standards, resource tagging, code-quality tools
- Troubleshooting quick-reference table
- Web investigation toolkit

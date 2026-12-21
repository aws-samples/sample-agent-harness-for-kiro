---
date: 2026-03-24
type: template
tags:
  - type/template
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Creating Project Workflows

How to create project-specific workflows that extend common prompts.

## When to Create a Workflow

Create a project workflow when:
- The common prompt needs project-specific tools, data sources, or steps
- The project has unique output formats or destinations
- Additional validation or standards apply in this project context

Do NOT create a workflow when:
- The common prompt works as-is for your project
- You only need minor parameter changes (just say "run X for {context}")

## Workflow File Template

Create `workflows/{name}.md` in your project:

```yaml
---
date: YYYY-MM-DD
type: workflow
acronym: XX
base_prompt: prompts/xx.md   # omit if standalone (no common prompt)
tags:
  - type/workflow
  - status/active
---

# Workflow Name -- Project (XX)

> Base: Read and execute `prompts/xx.md` first, then apply the additions below.

## Trigger
When this workflow runs (manual, daemon, alias).

## Additional Steps

### Additional: Step Name (extends base prompt step N)
Project-specific additions that run alongside the base prompt step.

### Override: Step Name (replaces base prompt step N)
Project-specific replacement that runs INSTEAD of the base prompt step.

## Output
What this workflow produces.
```

## Section Prefixes

Use these prefixes to clarify the relationship with the base prompt:

| Prefix | Meaning |
|--------|---------|
| `Additional:` | Runs IN ADDITION to the base prompt step |
| `Override:` | REPLACES the corresponding base prompt step |
| (no prefix) | Standalone step, not related to base prompt |

## Routing Table

Every project should have a `workflows/README.md` that lists:
1. All project workflows (with base_prompt references)
2. All common prompts available (no project override)

This is the single dispatch table for the project.

## Resolution Order

When the user says "run X":
1. Check project `workflows/README.md` for acronym X
2. If found → read workflow file, check for `base_prompt:`
3. If `base_prompt:` exists → read base prompt first, then apply workflow delta
4. If not found → check `prompts/X.md` directly
5. If neither → error

## Rules

- **No duplication**: if the base prompt already says it, don't repeat it in the workflow
- **Workflows are deltas**: they contain ONLY project-specific additions/overrides
- **Common prompts are generic**: they work across all projects without modification
- **One routing table per project**: `workflows/README.md` is the single source of truth

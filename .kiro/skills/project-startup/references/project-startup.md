---
agents:
  primary: zeus
  pipeline:
  - zeus
  - atlas
date: 2026-04-05
type: workflow
acronym: NPS
tags:
- type/workflow
- status/active
pii: none
tier: build
needs: []
description: Create a new project from scratch in a fixed sequence of steps.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# New Project Startup (NPS)

> Trigger: `NPS`, `new project`, `start project`

## Steps

1. **Gather info**: project name, slug (kebab-case), type (demo/internal/customer), description
2. **Run**: `python3 utils/project_startup.py "{name}" --slug {slug} --type {type} --desc "{desc}"`
3. **Verify**: check project directory, git remotes, common submodule, brain card
4. **Optional**: create the task tracker task via hephaestus
5. **Optional**: create conda environment: `conda create -n {slug} python=3.12 -y`

## What It Creates

```
$PROJECTS_HOME/{slug}/
├── .kiro/steering/steering.md   # Project-specific rules
├── src/ docs/ tests/ scripts/ config/ inbox/ logs/ secrets/
├── common/                      # Git submodule
├── main.py                      # Entry point
├── pyproject.toml               # Python config
├── .gitignore                   # Standard patterns
└── README.md                    # From template
```

Plus:
- GitHub repo (private) + GitLab remote
- The harness brain card: `projects/{slug}.md`
- Initial commit pushed to both remotes

## Dry Run

```bash
python3 utils/project_startup.py "Test Project" --slug test-proj --type demo --dry-run
```

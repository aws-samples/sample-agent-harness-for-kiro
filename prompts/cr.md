---
date: 2026-03-20
type: kiro-prompt
acronym: CR
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Code Review (CR)

**Aliases**: code review, audit code, review code, check quality

**Trigger**: `@cr` or say any alias above.

Use to get a thorough review of code quality and correctness.

**Reviewing a merge request?** Use the `code-review` skill (`.kiro/skills/code-review/SKILL.md`) instead: deterministic facts, a lens-by-lens rubric, a full 10-gate VG table and a READY / NOT-READY / NEEDS-HUMAN verdict. This prompt is for whole-project audits.

```
Do a full audit of {project/component}:
- Review code structure: file organization, naming, module boundaries
- Check for hardcoded values (regions, account IDs, secrets, emails)
- Verify error handling: are exceptions caught and logged properly?
- Check logging: structured? going to logs/ folder? CloudWatch for AWS?
- Review imports: circular dependencies? missing __init__.py?
- Check for code duplication (same logic in multiple places)
- Verify type hints on all function signatures
- Check docstrings on all public functions/classes
- Flag any security concerns (exposed secrets, public S3, missing auth)
- Verify .gitignore coverage (secrets/, data/, logs/, __pycache__/)
Present findings as: Critical / Warning / Info with file:line references.
```

---

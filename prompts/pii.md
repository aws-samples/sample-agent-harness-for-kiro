---
date: 2026-04-13
type: kiro-prompt
acronym: PII
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# PII Scan & Cleanse

**Aliases**: pii, scan for pii, cleanse git history, pii check, clean pii

**Trigger**: `@pii` or say any alias above.

Scan a project for PII in tracked files and git history, then optionally cleanse.

## Steps

### Step 1: Scan
Run the PII scanner on the current project:
```bash
python3 scripts/pii_cleanse.py scan --project .
```
Or from main.py: `python3 main.py --pii-scan`

Present findings grouped by type (email, name, phone, credential, etc.).

### Step 2: Review
If findings > 0, present a summary table:
- Total findings, tracked vs git history
- Top PII types and affected files
- Risk assessment (credentials = critical, names = medium)

Ask: "Want me to generate a cleanse plan?"

### Step 3: Plan (dry run)
```bash
python3 scripts/pii_cleanse.py plan --project .
```
Shows what git-filter-repo commands would run, what strings would be replaced,
what paths would be removed. No destructive changes.

### Step 4: Execute (requires explicit confirmation)
Only after user says "cleanse", "execute", "do it":
```bash
python3 scripts/pii_cleanse.py cleanse --project . --confirm
```
This rewrites git history. Backup is created automatically.

## Safety Rules
- NEVER run cleanse without explicit user confirmation
- ALWAYS show the plan first
- ALWAYS verify backup exists before proceeding
- After cleanse, run scan again to verify clean

## Reference
- Cleaner: `common/common_pii_git_cleaner.py` (PIIGitCleaner class)
- Checker: `common/common_pii_checker.py` (PIIChecker class)
- Ref arch: `knowledgebases/ref-arch-git-pii-cleanse.md`

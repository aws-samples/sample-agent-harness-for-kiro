---
name: disk-cleanup
description: 'Unified disk health + cleanup system. Use when: ''DC'', ''disk cleanup'', ''clean disk'', ''free space'', ''disk pressure'', ''archive to S3'', ''reclaim space'', ''package cache'', ''clean package cache'', ''old MCP versions''. Four tools: disk_health (monitor caches/logs/the personal docs store-item-count + auto-clean; --pkg-cache reclaims old vendored MCP package-server versions via the native daemon-aware cleaner), disk_review (discover large filesets, classify RECLAIMABLE/ARCHIVE/PROTECTED/REVIEW), archive_and_reclaim (git-safe tar->S3->verify->delete). Surfaced in SOS/EOS via --surface. Allowlist-only; dry-run first; never touches user data or live MCP tooling (the package cache version dirs reclaimed only via the daemon-aware GC, never rm).'
metadata:
  agent: zeus
  pipeline: zeus
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# DC: Disk Cleanup & Health (unified system)

Three tools, one flow (triage -> discover -> dry-run -> confirm -> verify):
- `utils/disk_health.py`: monitor + remediate (caches, runaway logs w/ retention,
  the personal docs store item-count guard); daily background run via .zshrc; `--surface` for SOS/EOS.
  `--reclaim [--confirm]` is the default low-risk one-shot (green caches + old vendored MCP package
  versions with an adaptive, in-use-aware window + old logs); reports real free-space change.
  `--downloads`: Downloads hygiene (`utils/downloads_hygiene.py`). chat-files cache
  auto-cleaned after 30 days; the Downloads root is report-only (stale >14d, duplicates,
  credential-looking names), never auto-moved or deleted.
- `utils/disk_review.py`: discover large filesets, classify (RECLAIMABLE / ARCHIVE /
  PROTECTED / REVIEW).
- `utils/archive_and_reclaim.py`: move large regenerable data to S3 (git-safe:
  tar -> upload -> verify -> delete only gitignored bulk). Bucket IaC:
  `deploy/cfn-benchmark-archive.yaml`.

## Execution
1. Read and execute `references/disk-cleanup.md` (the full DC workflow with all steps + safety rules).


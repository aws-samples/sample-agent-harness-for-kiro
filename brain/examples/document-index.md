---
date: 2026-01-15
type: document-index
pii: none
example: true
generated: true
source: process:document-indexer
indexed_at: 2026-01-15T08:00:00Z
sensitivity: internal
tags:
  - type/example
  - record/document-index
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

> **Synthetic example.** Every person, company, number and ID here is invented.

# Document index: Example Corp shared folder

| # | Document | Type | Modified | Sensitivity | Distill |
|---|----------|------|----------|-----------------|---------|
| 1 | Architecture overview v3.pdf | architecture | 2026-01-10 | customer | [[document-distill]] |
| 2 | Pilot plan.docx | plan | 2026-01-12 | customer | none yet |
| 3 | Public product FAQ.html | faq | 2025-12-01 | public | none |

Rules: the indexer reads source banners ("internal only", "restricted") into `sensitivity:`,
and anything not `public` never leaves the local brain. Full text is not stored here; only the
pointer and a distill.

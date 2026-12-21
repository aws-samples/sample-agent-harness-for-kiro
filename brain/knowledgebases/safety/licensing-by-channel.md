---
date: 2026-11-10
type: reference
pii: none
tags:
  - type/reference
  - topic/licensing
  - topic/security
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Licensing by distribution channel

Pick the licence and file headers from where the code is going, before the security loop stamps
anything. This is a template; confirm the rules with your organization's open-source office.

| # | Channel | Typical licence | Headers / files | Notes |
|---|---------|-----------------|-----------------|-------|
| 1 | Public sample repo or blog companion code | MIT-0 (no attribution required) | `LICENSE`, SPDX header `SPDX-License-Identifier: MIT-0`, a SAMPLE/DISCLAIMER note | Readers copy samples; no attribution clause keeps reuse frictionless |
| 2 | Public library or tool you will maintain | Apache-2.0 | `LICENSE`, `NOTICE`, SPDX headers | Patent grant; contributors expect it |
| 3 | Code handed to one team or colleague | MIT | `LICENSE` | Simple, permissive |
| 4 | Documentation or prose you publish | CC BY 4.0 | licence line in the README | Separate from the code licence |
| 5 | Third-party content you did not write | its original licence | keep its `LICENSE` / `NOTICE` in its own subtree | Never relicense; link instead of copying if the licence is incompatible (for example CC BY-SA docs inside an MIT-0 repo) |

Rules:
1. One licence per subtree. A mixed repo says which subtree is under which licence in the README.
2. Copied content keeps its licence and attribution; when in doubt, link to the source.
3. Content written with or by a colleague needs their consent before you publish it.
4. Re-run the licence check after every dependency change (see [[security-review-map]]).

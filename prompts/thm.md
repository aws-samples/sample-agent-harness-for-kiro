---
date: 2026-11-10
type: kiro-prompt
acronym: THM
pii: none
tags:
  - type/kiro-prompt
  - scope/global
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# THM: threat model (any project)

**Aliases**: threat model this, run a threat model, STRIDE this, what can go wrong, one-page
threat model, check my threat model, customer engagement check.

**Trigger**: `@thm` or any alias.

```
Threat model {feature/system} in the current project.
1. Read the procedure: run `thm guide skill` (prints the harness threat-modeling skill). If `thm`
   is not on PATH, run `$HARNESS_HOME/scripts/thm --install` first.
2. Prefer delegating to the daimon agent (mode B). Otherwise follow the skill yourself:
   scope one feature, confirm feature flags with me, `thm plan --features <flags>`, then drive
   @threat-modeling-mcp through the 9 phases (`thm guide <N>` per phase), pausing after the plan.
3. Export to <project>/.threatmodel/, run `thm check <file.tc.json> --features <flags>`, fix gaps.
4. Customer engagement check: run your engagement checker, `thm engagement-check` (optional, bring your own; read-only)
   and give me the attestation block. Never copy, run or upload customer code.
5. Offer the one-pager (`thm onepager`). Never call the system secure, compliant or
   production-ready; residual risk is the owner's decision.
```

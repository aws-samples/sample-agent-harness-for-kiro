---
date: 2026-09-28
type: kiro-prompt
acronym: sl
pii: none
tags:
  - type/config
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# SL: Security Loop

> Not shipped in this pack: `utils/security_loop.py`. It is optional tooling you bring yourself; docs/DEPENDENCIES.md says what it does and which parts are public. Until you add it, follow the steps by hand.

Trigger: `@sl`, "do the security review", "the security loop".

1. **READ** the workflow file `workflows/security-loop.md` in the current project (or
   `~/.kiro/prompts/../workflows/security-loop.md` in the harness). It defines the 7 stages.
2. **READ** the config `config/security-loop.yaml`.
3. **CREATE A TODO LIST** with all 7 stages (DETECT, CLASSIFY, GATE, REMEDIATE, RE-SCAN, CERTIFY,
   PUBLISH). The TODO list IS the proof of execution.
4. **IDENTIFY THE PACKAGE** to scan (zip or directory). If not given, ask. **Pick the profile**: `public-sample` (public/blog) or none (generic). Customer engagement code: stop, use the read-only customer engagement check (`thm engagement-check`) instead.
5. **EXECUTE**: run `python3 utils/security_loop.py --scan <package> [--profile <name>]` and dispatch the three
   subagents (aegis, hoplite, daimon) for the GATE stage exactly as the workflow specifies.
   hoplite and daimon MUST run-and-wait for terminal state, never report on partial data.
6. **NEVER SKIP** a stage. If one does not apply, mark N/A with a reason.
7. **NEVER fabricate a score.** If a scanner cannot run, it is UNVERIFIED = BLOCK. Report honestly.
8. **REPORT** the scorecard (numbered first column), verdict, integrity, per-scan provenance, and
   output paths. If BLOCKED, list residuals + which scans were UNVERIFIED.

Canary: if you produce a security-review verdict without having read `workflows/security-loop.md`
in THIS turn, STOP: you are improvising. Go back to step 1.

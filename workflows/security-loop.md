---
agents:
  primary: aegis
  pipeline:
  - aegis
  - daimon
  - hoplite
date: 2026-09-28
acronym: SL
title: Security Loop
description: End-to-end share/blog readiness: scan + certify + stamp a package to be shared
triggers:
- '@sl'
- do the security review
- the security loop
- run the security loop
type: workflow
pii: none
tags:
- type/workflow
tier: quality
needs: []
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Security Loop (@sl)

> Not shipped in this pack: `utils/security_loop.py`. It is optional tooling you bring yourself; docs/DEPENDENCIES.md says what it does and which parts are public. Until you add it, follow the steps by hand.

Run a package-to-be-shared through the full security pipeline: PII + secrets + ASH + the content-review service +
threat model, remediate/re-scan until clean, then ALWAYS stamp MIT + SAMPLE + DISCLAIMER, score,
and emit share-ready + blog-ready output you can trust.

**The TODO list IS the proof of execution.** Create it from all 7 stages below and never skip a step.
If a step does not apply, mark it N/A with a reason: do not silently drop it.

Orchestrator: `python3 utils/security_loop.py --scan <package> --config config/security-loop.yaml`

**Pick the channel profile first** (`--profile`, see `config/security-loop.yaml` `profiles:`):

| # | Profile | For | Licence | the content-review service | Remediation | Threat coverage |
|---|---------|-----|---------|--------|-------------|-----------------|
| 1 | (none) = generic | sample for one person/team | MIT | default | auto (validated) | informational |
| 2 | `public-sample` (+ `--no-stamp-prose` for blog prose) | public aws-samples / blog code (pre-publish security review) | MIT-0 + SPDX | its configured rubric + baseline | surface-only | informational |

No profile: the certificate records `profile.chosen: false` and the publish guard warns
(`HARNESS_SL_REQUIRE_PROFILE=1` makes it block). **Customer engagement code never goes through
the security loop** (it would copy, remediate, run and upload customer code): use a read-only
customer engagement check instead, `thm engagement-check <repo>` (optional, bring your own; see
`docs/DEPENDENCIES.md`). Map: `brain/knowledgebases/safety/security-review-map.md`.
Config: `config/security-loop.yaml`.

## Core principle
The orchestrator NEVER fabricates a scan result. Every gate score comes from a real tool artifact
on disk. A missing or non-terminal artifact = UNVERIFIED = BLOCK. Trust is structural.

## Stages (build the TODO from these)

1. **DETECT**: `security_loop.py` unpacks the package into `<work>/src/`, inventories files,
   detects languages, enforces size guard, writes `manifest.json`. Fail-closed if unreadable/oversized.

2. **CLASSIFY**: full PII scan + classify code/docs/config → `classification.json` (informational).

3. **GATE (parallel)**: dispatch the three subagents against `<work>/src/`:
   - `use_subagent(agent_name="aegis", query="PII + secrets gate on <work>/src, write findings to <work>/agent-out")`
   - `use_subagent(agent_name="hoplite", query="ASH + the content-review service run-and-wait on <work>/src, profile <name> (use its content-review rubric/baseline/purpose), write <work>/agent-out/ash.json and content-review.json: WAIT for terminal state")`
   - `use_subagent(agent_name="daimon", query="mode A: threat model <work>/src, write <work>/agent-out/threat.json only after validate_tc_schema passes; include tc_path (absolute path of the produced .tc.json) and features")`
     With `tc_path` present the loop adds agentic/OWASP coverage (`utils/threat_model_coverage.py`) to the report. Coverage is informational for every shipped profile.
   Then `security_loop.py` reads the agent artifacts + local scanners → `findings.json`.
   BLOCK on any PII ≥0.8, ASH CRITICAL/HIGH, the content-review service above baseline, or any UNVERIFIED scan.

4. **REMEDIATE**: for REVISE-level findings: mechanical scrub (reused scrubber) + agent-driven
   fixes. Record before/after in `remediation-log-N.json`. Skip if no findings.

5. **RE-SCAN**: re-run Stage 3 on changed files (full re-run every N iterations). Loop until clean
   or `max_iterations` (default 5). On exhaustion: BLOCK + honest residual report, never a false pass.

6. **CERTIFY**: `security_loop.py` stamps ALWAYS-artifacts (MIT LICENSE, SAMPLE headers on every
   source file, README banner, DISCLAIMER.md), runs `Stamper.verify()`, computes the 0–100 score,
   verifies every scan really ran, and writes `security-clearance.json`. BLOCK if integrity != VERIFIED
   or any artifact missing.

7. **PUBLISH**: only if integrity == VERIFIED and verdict != BLOCK: assemble
   `share/<pkg>-SAMPLE.zip` (cleaned + stamped tree + embedded SECURITY-SCAN-REPORT.md),
   `share/<pkg>-blog.md` (validated via blog_validator), and `report.md`. The
   `scripts/security-loop-publish-guard.sh` hook refuses any share/ emit if the certificate integrity
   is not VERIFIED.

## Report back
Present the scorecard table (numbered first column), the verdict (PASS/REVISE/BLOCK), the integrity
flag, per-scan provenance (state + verified + finding count), and the paths to the share zip, blog,
report, and certificate. If BLOCKED, list the exact residual findings and which scans were UNVERIFIED.

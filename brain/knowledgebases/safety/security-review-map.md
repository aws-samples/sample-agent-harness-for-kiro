---
date: 2026-11-10
type: reference
pii: none
tags:
  - type/reference
  - topic/threat-modeling
  - topic/security
generated:
  by: zeus/claude
  at: 2026-11-10T00:00:00+01:00
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Security review map: which check runs when

Part of [[threat-modeling-moc]]. Every tool named here is public; swap in your organization's
equivalents where you have them.

## By lifecycle stage

| # | Stage | Check | Agent / command | Output | Blocks? |
|---|-------|-------|-----------------|--------|---------|
| 1 | Design | Threat model (THM) | threat-modeling agent, `@thm` | `.threatmodel/*.tc.json`, one-page summary | advisory, or required by your release policy |
| 2 | Design | Challenge | socrates security review / premortem | findings table | advisory |
| 3 | Build (every change) | SAST, secrets, IaC scan | ASH (Automated Security Helper), git-secrets | scanner reports | Critical/High fixed before handoff |
| 4 | Before sharing code you own | Security loop (`@sl`) | PII/secrets gate, ASH, threat model | clearance file, share zip | yes, fail-closed |
| 5 | Public sample or blog code | Security loop with a public-sample profile (licence + headers) | drafting pipeline | clearance file plus licence check | your org's open-source approval |
| 6 | After deploy | Live exposure audit | an endpoint audit script (every Region) | OPEN / BY-DESIGN list | exit 2 on OPEN |
| 7 | Git history leak | History purge | rotate first, mirror backup, rewrite, verify | verified rewrite | human force-push |

## By what you are shipping

| # | You are shipping | Run |
|---|------------------|-----|
| 1 | A public sample or blog companion repo | Security loop with the public profile (MIT-0 or your chosen licence), then your org's release review |
| 2 | A sample for one team or colleague | Security loop (generic profile) |
| 3 | A live AWS endpoint | Threat model at design time; exposure audit before and after deploy (`secure-endpoint-audit` skill) |
| 4 | Code in someone else's environment | Their scanners and their process; never upload their code to your own tools without consent |

## Why more than one threat-modeling tool

- **awslabs threat-modeling MCP server:** human in the loop, phased STRIDE, uses the client LLM
  only, no diagrams. Best for quality.
- **Threat Composer AI (open source):** an automated starter model and diagrams from code; refine
  it in Threat Composer.
- **Threat Composer (open source web app):** workshops and editing; the import/export hub.

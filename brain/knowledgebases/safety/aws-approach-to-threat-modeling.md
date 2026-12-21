---
date: 2026-11-10
type: reference
pii: none
source: https://aws.amazon.com/blogs/security/how-to-approach-threat-modeling/
tags:
  - type/reference
  - topic/threat-modeling
generated:
  by: zeus/claude
  at: 2026-11-10T00:00:00+01:00
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# How AWS approaches threat modeling (AWS Security blog, updated Apr 2023)

Paraphrased from the public AWS Security blog, read 2026-11-10. Part of [[threat-modeling-moc]].

## Why and where

- Well-Architected Security pillar, SEC 1: keep a threat model as an up-to-date register of
  threats, prioritise them, adapt controls to prevent, detect and respond.
- Do it at the **workload feature** level, during design (whiteboard stage). It comes before code
  review, static/dynamic analysis and pen testing. Every feature change can add threats, so update.

## Four core steps

1. Identify assets, actors, entry points, components, use cases and trust levels in a design diagram.
2. List threats.
3. Per threat, identify mitigations (security controls).
4. Review a risk matrix: is each threat adequately mitigated?

Helpers: SAFECode Tactical Threat Modeling, OWASP Threat Modeling Cheat Sheet, OWASP Top 10, ASVS,
STRIDE, HiTrust threat catalog.

## Eleven tips

1. **Team sport.** Cover five personas (one person can hold several): Business (keeps controls from
   breaking requirements), Developer (knows the design), Adversary (thinks like an attacker, red
   team), Defender (designs operable controls), AppSec SME (moderates, endorses, scopes pen testing).
2. **Be consistent.** The method matters less than using one approach everywhere; reuse models of
   shared components; build an org threat catalog.
3. **Fit the delivery method.** Threat-model user stories go in the sprint/backlog.
4. **Use existing tooling** (wiki, issue tracker) so reviews can be asynchronous.
5. **Decompose.** Model features, not whole workloads. Minimum context: one asset, one entry
   point, two components. Do not threat model an AWS service alone; model your use and its config.
6. **Distribute ownership** to the feature team; AppSec moderates and raises the bar.
7. **Entry points** depend on the service type: S3 only exposes its API (you choose exposure);
   EC2 lets you add your own entry points on top of the API and OS (SSH/RDP).
8. **Come up with threats** ("what can go wrong?") with STRIDE or threat lists; grow a catalog.
9. **Mitigations and Shared Responsibility.** Your share varies: infrastructure (EC2: OS and up),
   container (RDS: engine config and up), abstracted (S3, KMS, DynamoDB: API actions and policies).
   Consider IAM, data protection, infrastructure security, logging and monitoring; reference the
   actual IaC/policy as evidence. Build negotiable **baseline controls** (e.g. encryption at rest,
   SCP guardrails); deviate only with a reason (lower data class, non-human access, ephemeral data).
10. **Decide when enough is enough** with a risk view; the persona mix creates healthy tension.
11. **Do not stall on the backlog.** Model new features now; schedule existing ones later.

Training: "Threat modeling for builders" workshop (free, Workshop Studio / Skill Builder).

---
date: 2026-11-10
type: moc
pii: none
tags:
  - type/moc
  - scope/brain
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Brain index (map of content)

## Harness design
- [[agentic-harness-engineering]]: the thesis (4C: Context, Capability, Control, Continuity)
- [[harness-primitives]]: 17 composable primitives with hand-rolled to managed spectra
- [[scheduled-agent-scoping]]: what actually constrains an unattended agent
- [[agent-design-standards]] · [[agent-orchestration]]: how agents are built and composed
- [[okf-knowledge-format]] · [[inbox-note-standard]] · [[frontmatter-contract]]: the brain format

## Learning (the Continuity layer)
- [[recursive-learning-agents]]: the self-improvement spectrum; model frozen, harness learns
- [[instinct-intelligence]]: merit gate, consolidation, human gate, one lossless schema
- [[corpus-clustering-graph-intelligence]]: dedup and clustering methods for short rules
- [[retro-review-taxonomy]]: how a periodic review triages learned-rule candidates
- Runnable loop: `learning/README.md`

## Quality
- [[evaluation-methodology]]: gates before grades
- [[experimental-methodology]]: controlled experiments
- [[review-teams]]: named review councils and when to use each
- [[anti-slop-framework]] · [[anti-slop-matrix]]: detect and score AI slop
- [[lesson-generated-artifact-whole-file-gate]] · [[lesson-first-engagement-anti-fabrication]]

## Communication
- [[comm-standards]]: quick reference
- [[01_communication_rules]] · [[03_pre_send_checklist]] · [[04_anti_patterns]] · [[06_research_methodology]]
- [[07_response_type_variants]] · [[08_tone_and_length_guide]] · [[09_review_workflow]] · [[14_voice_standard]]
- [[prior-comm-search-protocol]] · [[legal-guardrails-register]] (template)

## Research
- [[agentic-research-systems]] · [[research-source-weighting]]

## Safety
- [[safety-utils]]: the fail-closed safety floor
- [[threat-modeling-moc]] · [[security-review-map]] · [[owasp-genai-top-10s]] · [[aws-approach-to-threat-modeling]]
- [[licensing-by-channel]]

## Runbooks
- `bounded-test-runs` · [[runbook-hook-troubleshooting]] · [[runbook-agent-debugging]]
- [[post-history-rewrite-checklist]] · [[roadmap-one-item-at-a-time]]

## Reference
- [[README|Well-Architected index]] (question index with links to AWS docs)
- [[aidlc-input-templates]] (link to upstream)

## Record types (synthetic examples)
- `examples/README.md` lists one example per record type and which workflow writes and reads it.

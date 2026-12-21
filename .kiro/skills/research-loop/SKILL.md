---
name: research-loop
description: 'First-class agentic research. Use when: ''RL'', ''research loop'', ''run the loop'', ''deep research it'', ''research this properly''. Plan->gather(external+internal)->source-weight->citation-gate->cross-verify->independent-fact-check->synthesize->report->distill-to-brain->recursive-learn. depth=standard (lean) or deep (multi-agent fan-out + RC conclave + exec gate).'
metadata:
  agent: zeus
  base_prompt: prompts/re.md
  pipeline: zeus (plan) -> hermes x N + harness-internal-researcher (gather) -> source_score/citation_gate (weight+existence) -> socrates (cross-verify) -> aletheia (fact-check) -> clio/calliope (synthesize) -> themis (exec gate, if leadership) -> distill-to-brain -> recursive-learn
  triggers:
  - RL
  - research loop
  - run the loop
  - deep research it
  - research this properly
  requires:
    config:
    - config/research-loop.yaml
    utils:
    - source_score
    - citation_gate
    agents:
    - hermes
    - harness-internal-researcher
    - aletheia
    - socrates
    - clio
    - themis
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Research Loop (@rl)

## Execution
1. Read `config/research-loop.yaml` for limits and gates.
2. Read and execute `references/research-loop.md` (the full loop).
3. Never skip: source-weighting, citation-existence gate, cross-verify, independent fact-check.
4. Default `depth=standard`; escalate to `deep` for exhaustive/high-stakes questions.

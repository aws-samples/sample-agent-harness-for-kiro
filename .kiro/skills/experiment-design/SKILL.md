---
name: experiment-design
description: 'Design and execute rigorous controlled experiments. Use when: ''XD'', ''experiment design'', ''design experiment'', ''benchmark design'', ''rigorous experiment''. Multi-agent pipeline: design protocol → approve → execute → analyze → critique → report.'
metadata:
  acronym: XD
  version: 1.0.0
  agent: galileo
  pipeline: galileo @design → [user approve] → galileo @execute → galileo @analyze → socrates @xd → report
  inputs:
  - research question (what to compare, what to measure)
  - audience (internal, customer, public)
  - budget constraints (time, cost)
  outputs:
  - experiments/{name}/protocol.yaml (methodology)
  - experiments/{name}/report.md (shareable results)
  steps:
  - id: clarify
    type: llm_call
    description: Clarify research question, subjects, metrics, audience
  - id: design_protocol
    type: llm_call
    description: galileo @design produces protocol YAML with hypothesis, variables, metrics, bias mitigations
    tool: galileo
  - id: user_approve
    type: user_confirm
    description: Present protocol for approval before any execution
  - id: execute
    type: tool_call
    description: galileo @execute runs protocol steps, captures metrics, writes raw data
    tool: galileo (shell, fs)
  - id: analyze
    type: llm_call
    description: galileo @analyze computes statistics, effect sizes, comparison tables
    tool: galileo (python3)
  - id: critique
    type: llm_call
    description: socrates @xd reviews methodology for bias and validity threats
    tool: socrates
  - id: report
    type: file_write
    description: Assemble final report from protocol + analysis + critique
  - id: archive
    type: tool_call
    description: Commit artifacts, update status, offer sharing
  test_scenarios:
  - name: AI tool benchmark (Kiro vs Claude Code)
    given: Two coding tools, 5 tasks of escalating complexity, 7 metrics
    expected: Protocol YAML with bias mitigations, execution data, statistical comparison, methodology critique, shareable report
  - name: Quick config comparison
    given: Two Lambda memory configs, measure cold start + cost
    expected: Within-subjects design, 10 replications per config, effect size on latency
  - name: Null result
    given: Two approaches produce statistically equivalent results
    expected: Report honestly states no significant difference found, suggests larger sample or different metrics
  error_handling:
  - condition: Execution step fails (timeout, permission denied)
    action: 'Follow protocol failure_handling: retry_once or skip_and_note. Never silently ignore.'
  - condition: Socrates verdict = FLAWED
    action: Return to design step with critique feedback. User decides redesign or abandon.
  - condition: Session lost mid-pipeline
    action: Resume from status.yaml (tracks last completed stage)
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# XD: eXperiment Design

> **CLI equivalent**: `@xd` or say "experiment design", "design experiment", "benchmark design"
> **Source of truth**: `workflows/experiment-design.md`
> **Base prompt**: `prompts/xd.md` (read first, then apply workflow additions)

## Execution

Read and execute `workflows/experiment-design.md`. That file contains the full step-by-step procedure with failure handling, file structure, and pipeline orchestration.

## When to Use

Use XD (not EXP) when:
- Results will be shared with customers or leadership
- Multiple metrics need rigorous comparison
- Bias could invalidate conclusions
- Reproducibility matters (someone else should be able to repeat it)
- The experiment informs a purchase/tool decision

Use EXP for quick, informal A/B comparisons that don't leave the session.

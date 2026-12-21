---
date: 2026-09-24
modified: 2026-11-10
type: reference
pii: none
tags:
  - type/reference
  - domain/agentic
  - topic/harness-primitives
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Harness primitives: the composable taxonomy

A harness is not a monolith; it is a set of composable primitives. Describe any harness by
(a) which primitives it has and (b) how each is implemented, on a spectrum from hand-rolled files
to a managed cloud service. This subsumes the 4C + Calibration model
([[agentic-harness-engineering]]): each C is a cluster of primitives, and Calibration is the
discipline of measuring them.

## The organizing insight

Some primitives copy as files (prompts, skills, hooks, workflows). Others do not: **identity, cost
attribution, observability, runtime and knowledge** must be supplied by an environment. You can
`git clone` the files; you cannot clone those five. That is the individual -> enterprise
transition in one line.

## The 17 primitives (implementation spectra: hand-rolled -> managed)

### Core (every working harness has these)
1. **Context assembly:** what the model sees each turn. Raw concatenation -> templated system
   prompt -> just-in-time loading with progressive disclosure (skills) -> managed context assembly.
2. **Context management:** two primitives. **Compaction** (lossy summary at a threshold) and
   **offload/recall** (lossless move to a store plus a pointer). Manual clear -> truncate large
   results -> compact at a threshold -> agent-managed -> brain as the offload store.
3. **Memory:** short-term, long-term, episodic, semantic. In-context -> session files -> markdown
   memory -> vector store -> managed memory service with extraction and namespaces.
4. **Brain / knowledge store:** authored, maintained durable knowledge (distinct from raw memory).
   Flat files -> linked vault with wikilinks -> vector knowledge base -> knowledge graph -> managed
   knowledge base.
5. **Tooling and integration (MCP, skills, plugins):** curation is the real work. Hard-coded
   functions -> shell and file primitives -> MCP servers -> skills with progressive disclosure ->
   a governed catalog plus registry.
6. **Custom agents and subagents (orchestration topology):** delegation buys throughput and context
   hygiene (only the final answer returns). Single agent -> main plus helper -> role-split fleet ->
   named roster -> governed method with stages.
7. **Control and governance:** the richest spectrum, not binary. Prompt text -> advisory hooks
   (warn, do not block) -> deterministic blocking (exit 2) -> graduated interventions (ask, policy
   rules, Cedar) -> a governance ceiling that subagents inherit (tightest wins). Sub-property:
   **inheritance**, so a delegate cannot bypass the gate.
8. **Model supply and switching:** the harness should outlive any model. Hard-coded -> env-pinned
   provider -> multi-provider by name -> per-task routing and effort tiers -> managed mid-session switch.

### The five that do not copy as files (the supply layer)
9. **Identity and credential supply:** stored key -> environment credential -> keyless SSO with
   short-lived role credentials -> keyless CI publish via OIDC -> managed per-role permission sets.
10. **Token and cost management:** cost follows cache economics, not list price. None -> a local
    estimate -> prompt-cache economy (cache-read share is the key metric) -> per-principal
    attribution (tags) -> managed budgets and alarms.
11. **Telemetry and observability:** local logs (an observations JSONL) -> OTLP metrics -> OTLP
    events and traces -> managed agent observability.
12. **Runtime and autonomy (persistence, heartbeat, reconnect):** manual -> cron tied to a session ->
    a heartbeat daemon or long-lived gateway that survives sleep -> a managed agent runtime.
    "My loops need my laptop" is the typical scaling blocker.

### Cross-cutting
13. **Feedback loops / Continuity:** quality is external signal. None -> reflection and retry
    (plateaus) -> a verification gate -> review councils -> experiential memory and skill libraries
    -> human-gated self-improvement -> evals as a production gate. See [[recursive-learning-agents]].
14. **Workflows:** ad hoc -> slash commands -> a named dispatch table -> spec-driven governed phases
    -> scheduled, reactive or webhook-triggered runs.
15. **Output and publishing pipeline:** copy-paste -> file write -> templated render (brand tokens ->
    HTML -> PDF) -> keyless CI publish -> managed deploy where the agent never holds keys.
16. **Sandbox and isolation:** none -> OS sandbox -> a shell built for agents -> a managed cloud
    sandbox -> a per-session microVM.
17. **Human-in-the-loop interruption:** the approval surface is the real gate (no connected surface
    means mutating calls are refused). None -> one-line corrections -> clarifying question first ->
    explicit stage gates -> a dashboard of approvals with a bounded trust window.

## The shared irreducible core

Every working harness has: **(1) an instruction contract, (2) memory, (3) a way to split work,
(4) a control boundary, (5) a verification gate, (6) repeatable workflows.** Everything else is
differentiation, mostly the five that do not copy as files, plus sandbox and output pipeline.

## Scoring matrix (0-3 maturity: none / ad hoc / managed / enterprise-governed)

Rows are the 17 primitives, columns are the harnesses you compare. Typical shapes:
- **A personal harness:** a tall, narrow spike, strong on context, capability and calibration, with
  a cliff on the shared-infrastructure rows (identity, cost, runtime, observability).
- **A governed enterprise method:** the mirror image, strong on the supplied rows, minimal on
  individual craft.
- **Open agent platforms and SDKs:** the supply answer to the cliff (managed runtime, defaults).

## The best harness depends on altitude
- **Individual:** own the chassis, batteries-included defaults, just-in-time context, one hard gate,
  a heartbeat.
- **Enterprise:** supply the floor: managed memory and knowledge base, an MCP registry, a governed
  skill catalog, per-role identity, cost attribution, managed runtime.
- **Deployed agent:** scoped tight, gates enforced at runtime, continuous evaluation.

## Choices worth discussing
1. Heartbeat daemon vs managed runtime.
2. An LLM-maintained wiki, ground-truthed by deterministic roll-up scripts.
3. Keyless inference plus keyless publish: short-lived SSO credentials and OIDC, no stored keys.
4. Prompt-cache economy: plan rollouts on cache-hit ratio, not list price.
5. Advisory vs blocking hooks: advisory is fine for one operator; a team needs a boundary the agent
   cannot weaken, inherited by subagents.

## Frontier per core primitive (perishable, verify before citing)
1. **Instruction contract:** `AGENTS.md` plus Agent Skills with progressive disclosure.
2. **Memory:** managed memory layers with asynchronous consolidation; memory poisoning is a new
   attack surface (see [[owasp-genai-top-10s]], ASI06).
3. **Split work:** the A2A protocol alongside MCP; supervisor, swarm and graph topologies.
4. **Control boundary:** policy as code (Cedar or OPA/Rego) as a decision point in front of every tool call.
5. **Verification gate:** LLM-as-judge and agent-as-a-judge, a CI gate on a golden dataset.
6. **Workflows and autonomy:** durable execution (checkpoint every step, resume from failure).

## Related
- [[agentic-harness-engineering]] · [[recursive-learning-agents]]

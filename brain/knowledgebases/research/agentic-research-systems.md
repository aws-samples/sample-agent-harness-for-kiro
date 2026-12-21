---
date: 2026-09-15
type: reference
domain: agentic
topic: research-systems
pii: none
status: active
verify_by: 2026-Q1
tags:
  - type/reference
  - domain/agentic
  - topic/research-systems
  - project/harness
  - scope/research-loop
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Agentic Research Systems

How state-of-the-art agentic / deep-research systems are architected and operated.
Distilled from parallel deep research (2026-09-15) to inform the harness's first-class
Research Loop capability.

> Provenance convention: `[source, date, tier]`. External benchmark numbers are
> perishable: re-verify before any customer-facing use (Brain Trust Rule).

## The canonical deep-research pipeline

Leading systems converge on a six-stage backbone (open_deep_research spine):

```
clarify -> brief -> supervisor(plan) -> parallel-gather -> compress -> report
```

Expanded to the stages that actually matter for quality:

1. **Query understanding / clarification**: restate intent, scope, desired output shape.
2. **Decomposition**: break the question into N sub-questions. STORM adds
   *perspective-guided* decomposition (simulate multiple expert viewpoints) which beats
   naive question generation for coverage [STORM, arXiv 2402.14207, 2024-04, T1].
3. **Planning**: persist a plan to a file BEFORE gathering (context-overflow defense).
   Scale effort to complexity (1 / 2-4 / 10+ subagents).
4. **Parallel sub-question search (MAP)**: each sub-question gets its own worker with
   its own context window; retrieval per worker: query-expand -> HyDE -> hybrid
   (BM25+vector) -> rerank -> iterative-deepen.
5. **Evidence extraction**: compress each source to atomic claims + provenance.
6. **Reflection / gap detection (LOOP)**: read findings, detect gaps, spawn more
   workers or narrow; bounded by an iteration cap (no unbounded recursion).
7. **Cross-verification**: reconcile conflicts; kill single-source assertions.
8. **Synthesis (REDUCE)**: outline-first, section-parallel, dedup.
9. **Report generation + citation**: grounded writing with inline citations.

## Architectural patterns

| Pattern | What it is | When to use |
|---------|-----------|-------------|
| **Orchestrator-worker** (lead + subagents) | A lead agent plans and spawns workers, each with isolated context; results fan back in | Broad research; Anthropic's multi-agent system reports large lift over single-agent [T1, perishable] |
| **Plan-and-execute** | Plan the full trajectory, then execute steps | Predictable, auditable; pairs with persisted plan file |
| **ReAct** (reason+act interleaved) | Think -> act -> observe loop | Narrow, tool-heavy lookups; can drift on long horizons |
| **Reflect -> gap -> gap-query loop** | Bounded recursion that detects missing coverage and re-queries | The iteration engine; must be capped |
| **Map-reduce over sources** | Parallel per-source summarize, then merge | Aggregating 20+ sources with corroboration |
| **Perspective decomposition** (STORM) | Simulate expert personas to generate better sub-questions | Improves breadth/coverage before gather |

## How leading systems do it (observed)

- **Anthropic multi-agent research system**: orchestrator-worker; subagents get
  separate context windows; reports ~90.2% lift over single-agent and notes ~15x token
  usage vs chat, with ~80% of performance variance attributable to token budget
  [anthropic.com/engineering/built-multi-agent-research-system, 2025-06-13, T1: perishable numbers].
- **OpenAI Deep Research**: single-agent trained with RL for research (contrast to the
  multi-agent prompt-orchestration path). the harness is architecturally forced onto the
  multi-agent path because it cannot RL-train a model.
- **Google Gemini Deep Research**: async, long-running execution with a persisted plan
  the user can review/edit before the run.
- **STORM (Stanford)**: perspective-guided question asking + simulated expert dialogue
  to expand coverage before writing [arXiv 2402.14207, 2024-04, T1].
- **Perplexity**: fast retrieval + inline citation, lighter synthesis depth.

## Retrieval strategies

- **Query expansion**: generate multiple query variants per sub-question.
- **HyDE** (Hypothetical Document Embeddings): embed a hypothetical answer to improve
  recall; reported large precision lift [HyDE, arXiv 2212.10496, 2022-12, T1: perishable].
- **Hybrid search**: fuse lexical (BM25) + dense (vector) retrieval.
- **Re-ranking**: cross-encoder rerank of the fused top-K.
- **Iterative deepening**: expand promising branches, prune dead ends within the cap.

## Known failure modes and mitigations

| Failure mode | Mitigation |
|--------------|-----------|
| **Verification inertia** (agent accepts unverified claims): #1 empirical failure | Cross-verify is a MANDATORY separate stage, never optional [arXiv 2607.17291, 2026, T1] |
| **Citation hallucination** (fabricated/broken URLs, 3-13% agent rate) | Separate citation-existence gate: HEAD-request + Wayback; auto-drop unresolvable [arXiv 2604.03173, 2026, T1] |
| **Shallow coverage** | Perspective decomposition (STORM) + gap-detection loop |
| **Source bias transfer into synthesis** | Neutral-synthesis prompt; independent fact-check pass reads claims-vs-sources |
| **Context overflow** | Subagents with isolated windows; pass file references not payloads; plan persisted to disk |
| **Token/cost blowout** (~15x) | Scale-to-complexity guardrail; per-role model tiering (cheap for query-gen, strong for grounded writing; measure the cost of your own runs) |

## Proposed reference pipeline for the harness

Summary: open_deep_research
spine, mapped to zeus (plan) -> hermes×N (parallel gather) -> aletheia (source-weight +
fact-check) -> socrates (mandatory cross-verify) -> clio/calliope (synthesize) ->
themis (exec gate) -> distill-to-brain -> recursive-learn. Stages verify/synthesize/gate
reuse the existing review-conclave pipeline (see [[review-teams]]).

## Sources

- Anthropic multi-agent research system: anthropic.com/engineering/built-multi-agent-research-system, 2025-06-13, T1 (perishable metrics).
- STORM: arXiv 2402.14207, 2024-04-08, T1.
- HyDE: arXiv 2212.10496, 2022-12, T1.
- Citation URL hallucination (3-13%): arXiv 2604.03173, 2026, T1.
- Verification inertia: arXiv 2607.17291, 2026, T1.
- open_deep_research (archived read-only 2026-08-21): github.com/langchain-ai/open_deep_research, MIT.

## Related

- [[research-source-weighting]]
- [[recursive-learning-agents]]
- [[06_research_methodology]]
- [[agent-orchestration]]

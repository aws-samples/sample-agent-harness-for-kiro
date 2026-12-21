---
date: 2026-09-14
type: reference
pii: none
tags:
  - type/reference
  - domain/agentic
  - topic/recursive-learning
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Recursive / Self-Improving Learning in Agentic Systems

> Research distillation on self-improving agents.
> Provenance convention: `[source, date]`. arXiv IDs given where available.
> Vendor claims marked; benchmark numbers are perishable: verify before external use.

## The core idea

A **self-improving agent** gets better at its tasks over time **without retraining
the underlying model weights.** The model stays frozen; the *harness around it*
learns: accumulating heuristics, skills, memories, or even editing its own prompts
and tools. This is the distinction that matters for harness engineering: improvement
lives in the **scaffold**, not the weights.

There is a spectrum, from lightest to most aggressive:

1. **Reflection / verbal reinforcement**: the agent critiques its own trajectory and retries.
2. **Trajectory-informed / experiential memory**: lessons extracted from past runs are stored and retrieved into future context.
3. **Skill libraries**: the agent writes reusable skills (code or natural language) it can call later.
4. **Self-evolving harnesses**: the agent inspects its own rollouts and edits its prompts, tools, and memory.
5. **Source-level self-modification**: the agent rewrites its own codebase (highest capability, highest risk).

## Techniques (with leading examples)

### 1. Reflection / verbal reinforcement learning
- **Reflexion** (Shinn et al., arXiv **2303.11366**): the seminal method: the agent
  generates self-reflective commentary on a failed attempt, keeps it in context, and
  retries. Works with scalar or free-form feedback; improves sequential decision-making,
  coding, and reasoning over a baseline agent. [arXiv 2303.11366, 2023]
- **Limit (independent):** later work finds *"self reflections tend to repeat earlier
  misconceptions and do not introduce new reasoning paths on difficult examples."*
  [MAR: Multi-Agent Reflexion, arXiv 2512.20845]: reflection is not a free lunch.

### 2. Experiential / trajectory-informed memory
- **Experiential Reflective Learning (ERL)** (arXiv **2603.24639**): reflects on task
  trajectories to generate transferable **heuristics**; at test time the relevant
  heuristics are retrieved and injected into context. **+7.8% success over a ReAct
  baseline on Gaia2**; finding: **selective retrieval is essential**, and heuristics
  transfer better than few-shot trajectory prompting. [arXiv 2603.24639] *(perishable number)*
- **SAGE: Self-evolving Agents with Reflective and Memory-augmented Abilities**
  (arXiv 2409.00872): reports large gains, especially on smaller models. [arXiv 2409.00872] *(vendor-of-method claim; perishable)*
- This is the dominant enterprise-safe pattern: **learn in the memory store, not the weights.**

### 3. Skill libraries (skill acquisition)
- **Voyager** (Wang et al., 2023): the canonical example: an LLM agent in Minecraft
  writes, stores, and reuses executable **skills**, building an ever-growing skill
  library and exhibiting open-ended exploration. Established the "agent writes its own
  reusable skills" pattern.
- **Ratchet: A Minimal Hygiene Recipe for Self-Evolving LLM Agents** (arXiv **2605.22148**):
  a frozen LLM **writes, retrieves, curates, and retires its own natural-language
  skills.** Key contribution is *hygiene*: outcome-driven retirement, a bounded
  active-cap on skills, meta-skill authoring guidance, pattern canonicalisation. This
  directly addresses skill-library rot. [arXiv 2605.22148]

### 4. Self-evolving harnesses (edit own prompts/tools/memory)
- **What Self-Evolution Encodes Across Languages and Models** (arXiv **2608.10178**):
  defines self-evolving harnesses as *"closed-loop systems in which an agent inspects
  its own rollouts and edits its prompts, tools, and memory."* Notes they reliably
  improve coding agents, but prior work reports **aggregate gains rather than analyzing
  what the evolved artifacts actually encode**: an honest limitation. [arXiv 2608.10178]
- **Evolving Agent Harnesses Through Natural Selection** (arXiv **2608.07545**):
  *"no gold labels and no hand-picked winners, only survival of the fitter variant
  under measured fitness, with the model itself left unchanged."* Evolution operates
  on the **harness**, model frozen. [arXiv 2608.07545]

### 5. Source-level self-modification (the aggressive end)
- **Darwin Gödel Machine (DGM)** (Zhang et al., arXiv **2505.22954**, 2025-05): a
  self-improving system that **iteratively modifies its own code** (improving its own
  ability to modify code) and **empirically validates each change against coding
  benchmarks**, maintaining an archive of diverse agents (open-ended, Darwinian). Key
  honesty: the original Gödel-machine ideal is *"in practice impossible to create due
  to the inability to prove the impact of most self-modifications"*: DGM substitutes
  **empirical validation** for proof. [arXiv 2505.22954]
- **Gödel Agent** (arXiv 2410.04444): self-referential framework enabling recursive
  self-improvement without predefined routines. [arXiv 2410.04444]
- **Bounded-risk variants**: e.g. a Gödelian outer loop governed by **PAC-style
  statistical safeguards** to limit harmful modifications (AI4Science docking study).
  [NeurIPS 2025 poster]: the research direction is toward *bounded*, gated self-modification.

## Managed / productized memory (the industry moving the floor up)
- **Google Vertex AI Agent Engine "Memory Bank"**: public preview **2025-07-08**, persistent agent memory. [Virtualization Review, 2025-07-09]
- **Amazon Bedrock AgentCore Memory**: managed short- and long-term memory.
- **Anthropic**: memory tool (public beta) + persistent memory for Managed Agents; a customer case study reports far fewer first-pass errors on long-running agents [third-party, unverified].
- **OpenAI ChatGPT** cross-chat memory (three layers: saved facts, chat-history reference, behavioral inference); **Gemini Personal Context**. [practitioner analyses, 2025-2026]
- Open-source: **Mem0, Letta, Zep** (the projects publish token-reduction claims that this note does not verify. Perishable/vendor).

## 2025-2026 SOTA summary
- **Consensus direction:** improvement is being pushed **into the harness (memory,
  skills, evolved prompts/tools)** with the **model frozen**: safer, cheaper, and
  more controllable than weight updates or unfettered self-modification.
- **Reflection alone plateaus**; **experiential heuristics + selective retrieval** is
  the reliable workhorse; **skill-library hygiene (retirement/caps)** is now recognized
  as necessary, not optional.
- **Full recursive self-modification (DGM/Gödel Agent)** works empirically but is gated
  behind **benchmark validation and statistical safeguards**: nobody credible ships
  unbounded self-rewriting.

## Risks and limits (independent)
1. **Reflection echo-chamber**: reflections repeat prior misconceptions on hard cases. [arXiv 2512.20845]
2. **Skill/memory rot**: unbounded skill libraries degrade; you need retirement, caps, canonicalisation. [Ratchet, arXiv 2605.22148]
3. **Unprovable benefit**: you cannot prove a self-modification is net-positive; you can only **empirically validate** it. [DGM, arXiv 2505.22954]
4. **Memory poisoning / prompt injection** into the persistent store: a new attack surface (AWS explicitly calls out guardrails against memory poisoning).
5. **Opacity**: self-evolved artifacts are gains without explanation of *what* was learned. [arXiv 2608.10178]
6. **Cost/latency overhead** of the improvement loop (reflection, evaluation, resets add tokens).

## Relation to harness engineering (Continuity layer)

In the **4C** model (Context, Control, Capability, Continuity), recursive learning is
the **CONTINUITY** pillar: *how the whole system gets better over time.* The frozen
model does not learn; **the harness learns around it.** This is exactly the
architectural bet a well-engineered harness makes.

### Mapping to the harness's own loop
the harness implements a **human-gated, weight-frozen continuity loop**:
a concrete, safe instance of the SOTA patterns above:

```
observe  ->  cassandra  ->  instinct  ->  human-gate  ->  steering/prompt/agent update
(hooks)      (pattern       (proposal    (weekly review)      (the "weights" of the harness)
             detection,     with
             transcripts)   confidence
                            scoring)
```

| SOTA technique | the harness analogue |
|---|---|
| Trajectory logging | `observe` hooks → `logs/observations.jsonl` |
| Reflection / pattern extraction | **cassandra** analyzes session transcripts for behavioral patterns |
| Heuristic/skill formation | **instinct** proposals (confidence 0.3–0.95) |
| Bounded self-modification (DGM's empirical validation; PAC safeguards) | **human gate in the weekly review**: the mandatory review step *is* the harness's safeguard against unprovable self-modification |
| Skill-library hygiene (Ratchet) | steering/prompt/agent files are versioned, pruned, golden-source-controlled |
| "Model frozen, harness learns" | the harness never touches model weights; it evolves steering, prompts, and agent configs |

**Framing line:** *"You cannot prove a self-improvement is beneficial:
the state of the art (Darwin Gödel Machine) replaces proof with empirical validation,
and the responsible variants add statistical or human gates. the harness's Continuity layer is
exactly this: observe → detect → propose → **human-gate** → update the harness, with the
model left frozen. Self-improvement belongs in the scaffold, behind a gate, not in the
weights, and not unbounded."*

## Sources
- Reflexion: Language Agents with Verbal Reinforcement Learning. ArXiv 2303.11366, 2023.
- Experiential Reflective Learning for Self-Improving LLM Agents: arXiv 2603.24639.
- Ratchet: A Minimal Hygiene Recipe for Self-Evolving LLM Agents. ArXiv 2605.22148.
- SAGE: Self-evolving Agents with Reflective and Memory-augmented Abilities. ArXiv 2409.00872.
- Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents. ArXiv 2505.22954, 2025-05.
- Gödel Agent: A Self-Referential Framework for Recursive Self-Improvement. ArXiv 2410.04444.
- What Self-Evolution Encodes Across Languages and Models: arXiv 2608.10178.
- Evolving Agent Harnesses Through Natural Selection: arXiv 2608.07545.
- MAR: Multi-Agent Reflexion Improves Reasoning. ArXiv 2512.20845.
- Google Vertex AI Memory Bank public preview. Virtualization Review, 2025-07-09.

## Applied to a Research Capability (the Research Loop)

Research is the *ideal* target for the harness's weight-frozen, human-gated recursive learning,
because research produces **verifiable outcomes** (a claim is later confirmed or
contradicted): the exact empirical-validation signal DGM says you need to replace
unprovable self-modification [arXiv 2505.22954]. Five learning surfaces stack on the
base plan->gather->verify->synthesize pipeline, each mapped 1:1 onto an existing the harness loop
stage (so this is an *extension* of the harness, not a new subsystem):

| # | Surface | Mechanism | the harness loop stage | Store |
|---|---------|-----------|----------------|-------|
| 1 | **Research-memory** | Retrieval over prior *claims* in `docs/research/` (see `learning/recall.py`); retrieve before you gather; freshness guard on perishable claims | observe->instinct (retrieval half) | `docs/research/` |
| 2 | **Query/strategy learning** | ~8 topic-classes; per-class source-ordering heuristics distilled by `instincts.py` (reorder, never skip) | observe->cassandra->instinct | `instincts.md` |
| 3 | **Source-credibility learning** | Trust weights that move on confirm/contradict; bounded moves + tier-floor prior; aletheia contradiction = update trigger | observe->cassandra->instinct + gate | `source-credibility.md` |
| 4 | **Research-quality reflection** | Fitness = `verified_ratio` + `gate_score` + `used_in`; cassandra reflects on research trajectories | reflection (cassandra) | quality obs |
| 5 | **Human-gate** | Durable changes routed through the weekly review via `evolution-proposals.md` | human gate | `evolution-proposals.md` |

**One-line invariant:** *retrieval and ordering are automatic; truth is always
re-verified; durable harness change is always human-gated.*

**Loop wiring:** `plan -> gather -> verify -> synthesize -> report -> observe(hooks) ->
cassandra(patterns) -> instinct(distill) -> human-gate -> back to plan`.

**Research-specific risks** (specialized from the risk list above): reflection
echo-chamber (mitigated: heuristics reorder, never skip verification); credibility-store
poisoning (mitigated: bounded moves, tier floor, normalized domain keys, human gate);
memory rot (mitigated: archival + bounded active corpus + TTL); perishability (mitigated:
freshness guard + Brain Trust live-reverify).

## Related
- [[agentic-harness-engineering]]
- [[instinct-intelligence]]
- [[agentic-research-systems]]
- [[research-source-weighting]]

## RRSI: Regularized Recursive Self-Improvement of Agent Harnesses (external, 2026-09)

arXiv:2609.24972, Apache-2.0. Evolves the harness (prompts/control-flow/tools/memory/context/skills/sub-agents) around a **frozen** model with **regularized search** to stop benchmark overfitting: annealed edit budget + history-conditioning + stall-exploration (proposal); leakage critic + noise floor + cost rule + pruner (selection). Candidates in git worktrees, auditable edit-history JSONL. +6.0 evolve / +4.3 OOD across 8 benchmarks, ~30% fewer policy tokens. The public reference for human-gated, non-overfitting harness self-improvement: the Continuity layer done with a guard rail.

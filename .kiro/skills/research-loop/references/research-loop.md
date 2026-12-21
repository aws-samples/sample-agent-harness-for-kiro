---
date: 2026-09-15
type: workflow
acronym: RL
base_prompt: prompts/re.md
tags:
- type/workflow
- project/harness
- scope/research-loop
- status/active
agents:
  primary: zeus
  pipeline:
  - zeus
  - hermes
  - harness-internal-researcher
  - aletheia
  - socrates
  - clio
  - themis
pii: none
tier: quality
needs:
- enterprise-search
description: Plan, gather, weight sources, citation gate, cross-verify, fact-check, distil to the brain.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Research Loop (RL / @rl)

> First-class agentic research. Composes the harness's existing research assets into one
> orchestrated, source-weighted, fact-checked, brain-distilled pipeline.
> Base: read `prompts/re.md` first, then apply this loop.
> Config: `config/research-loop.yaml`.

**Aliases**: RL, research loop, run the loop, deep research it, research this properly

## When to use
- Any non-trivial research question where a single web search "doesn't cut it."
- When you need weighted sources, independent fact-checking, and a cited report.
- `depth=deep` for exhaustive multi-agent fan-out; `depth=standard` (default) for a
  lean single-orchestrator run.

## The Loop (stages)

Load `config/research-loop.yaml` for limits. Scale effort to complexity.

### 0. Intake + Plan (zeus)
- Clarify intent, scope, and desired output shape (one question if `allow_clarification`).
- STORM-style perspective decomposition into `breadth` sub-questions.
- Pick complexity tier (simple/medium/complex) -> number of research units.
- **Retrieve before you gather (research-memory, Surface 1):** run
  `python3 -c "from utils.research_recall import research_recall; import json; print(json.dumps(research_recall('<topic>'), indent=1))"`
  to RAG over the harness's OWN prior research (`docs/research/`). Inject the returned prior CLAIMS
  into the plan as starting context (not a blank page): repeat/adjacent questions get faster
  + deeper. **Freshness guard (Brain Trust Rule):** any claim with `stale: true` is PERISHABLE
  and past its window: do NOT reuse it as fact; its `note` says RE-VERIFY LIVE in the gather
  stage. Empty result = no prior research on this topic (start fresh). Fail-soft: if recall
  errors it returns []: never blocks the loop.
- **Persist the plan to a file before gathering** (context-overflow defense).
- Reuse `re.md` as the plan template.

### 1. Parallel Gather (hermes x N + harness-internal-researcher)
- For EXTERNAL sub-questions: hermes runs query-expand -> HyDE -> hybrid
  (`brain_search.py` BM25+vector) -> rerank -> iterative-deepen; and/or
  `local_rag_research(topic, sources=...)`.
- For INTERNAL sub-questions (wiki, the docs store, the doc source, SSO SPAs like the portal app/the events app):
  delegate to **harness-internal-researcher** (enterprise_search + the docs store + internal Q&A service +
  Chrome daemon). See [[private-source-research/SKILL]].
- `depth=deep`: spawn up to `max_concurrent_research_units` subagents, each its own
  context window; pass file references, not payloads.
- Each worker returns atomic claims + provenance `{source, url, date, tier, primary}` to a file.

### 2. Source-weight (utils/source_score.py)
- Score every claim's source: `score_source(Source(...))` -> composite S + verdict.
- Below `min_composite_score_to_cite` (4.0) -> abstain / flag UNVERIFIED.
- N=1 never exceeds LIKELY; "confirmed" only via a PRIMARY source.

### 3. Citation existence gate (utils/citation_gate.py)
- `check_urls([...])` on every cited URL. BROKEN -> auto-drop (feeds -10 penalty).
- UNKNOWN (network error) -> flag, do not silently pass.

### 4. Cross-verify (socrates): MANDATORY, never optional
- Reconcile conflicts; kill single-source assertions; CONFLICTED is explicit
  (present both sides, never silently resolve). Verification inertia is the #1
  empirical failure mode.

### 5. Independent fact-check (aletheia)
- Separate pass reading claims-vs-sources. Verdict + composite S + evidence snippet.
- **No evidence snippet = no verdict** (FEVER rule).

### 6. Synthesize (clio / calliope)
- Outline-first, section-parallel, dedup. Neutral-synthesis prompt (bias guard).

### 7. Exec gate (themis): conditional
- Only for leadership-audience reports. CONFLICTED claims surfaced, never hidden.

### 8. Distill-to-brain (zeus / hermes)
- Write report to `docs/research/{date}-{slug}.md` with front-matter v2
  (`entities`, `claims[]` w/ provenance+tier+perishable, `verification_status`,
  `used_in`, `archived`).
- Tag perishable claims with `verify_by:`. pii:none gate before any KB commit.
- If reusable knowledge -> promote to `knowledgebases/{slug}.md`.

### 9. Recursive-learn (learning_loop.py + cassandra + instincts.py): gated
- Only when corpus >= `min_corpus_runs` (20). Emit strategy/credibility observations;
  cassandra reflects; instincts distills; durable changes -> WR human-gate.
- See [[recursive-learning-agents]] "Applied to a Research Capability."

## Output
A cited report where every claim carries `{claim | verdict | S | source(title,url,date,tier,primary) | evidence snippet}`, every URL passed the existence gate, single-source claims are hedged, and perishable claims are flagged with `verify_by:`.

## Depth modes
| Mode | Fan-out | Gates | Use |
|------|---------|-------|-----|
| `standard` (default) | 1 orchestrator | weight + citation + cross-verify + fact-check | most questions |
| `deep` | up to 5 hermes units + internal-researcher | all above + RC conclave + exec gate | exhaustive / high-stakes |

## Reused assets
`re.md`, `brain_search.py`, `desktop-research`, `review-conclave`, `aletheia`,
`06_research_methodology.md`, `learning_loop.py`/`cassandra`/`instincts.py`, `docs/research/`.
New: `research-loop.yaml`, `source_score.py`, `citation_gate.py`, `research_recall.py`,
`harness-internal-researcher` agent, `private-source-research` skill.

## Related
- [[agentic-research-systems]]
- [[research-source-weighting]]
- [[recursive-learning-agents]]
- [[private-source-research/SKILL]]

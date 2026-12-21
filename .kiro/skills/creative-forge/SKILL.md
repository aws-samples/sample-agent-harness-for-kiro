---
name: creative-forge
description: 'Creative production pipeline for original content. Use when: ''forge'', ''create together'', ''creative pipeline'', ''build content''. Agents collaborate to research, draft, design, and assemble. Complement to the communication gate (review pipeline).'
metadata:
  agent: zeus
  pipeline: hermes → calliope → athena → zeus
  aliases:
  - forge
  - creative pipeline
  - build together
  - create content
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# The creative pipeline: Creative Production Pipeline

Multi-agent creative pipeline where specialists BUILD together. Specialists research, draft, design and assemble together.

**The communication gate reviews. The creative pipeline creates.**

## When to Use
- Blog posts, technical documents, presentations
- Any content requiring: research + writing + structural design + assembly
- When content needs multiple perspectives DURING creation, not just after
- Manual trigger: "forge", "creative pipeline", "run the forge"

## The creative pipeline: Members

| # | Agent | Role | What They Bring |
|---|-------|------|-----------------|
| 1 | **hermes** | Researcher | Gathers raw material: facts, sources, prior art, examples, data points |
| 2 | **calliope** | Writer | Transforms research into narrative: voice, structure, flow, human markers |
| 3 | **athena** | Architect | Designs the skeleton: information hierarchy, visual structure, reader journey |
| 4 | **zeus** | Assembler | Consolidates outputs, resolves conflicts, fills gaps, produces final artifact |

## Execution

### Stage 1: Research Gathering (hermes)

```
use_subagent(agent_name="hermes", query="Deep research for: {brief}. 
Gather: (1) Key facts and metrics from authoritative sources, (2) Prior art, what exists in this space already, (3) Unique angles, what hasn't been said, (4) Concrete examples and anecdotes available, (5) Reader objections to preempt.
Output: structured research brief with source attribution.")
```

**Output**: Research brief (facts, angles, gaps, examples, sources).

### Stage 2: Narrative Draft (calliope)

```
use_subagent(agent_name="calliope", query="Write a compelling draft using this research brief: {hermes_output}.
Follow: communication standards (anti-LLM voice, specificity, PSA arc if blog).
Include: [INSERT] markers for human-only content.
Voice: {voice_guidance}
Output: full draft with narrative flow.")
```

**Output**: Complete narrative draft with [INSERT] placeholders.

### Stage 3: Structural Design (athena)

```
use_subagent(agent_name="athena", query="Evaluate and redesign the structure of this draft: {calliope_output}.
Assess: (1) Information hierarchy: does the reader learn things in the right order? (2) Pacing, where will attention drop? (3) Visual opportunities, where should diagrams, tables, code blocks break up prose? (4) Section balance, which sections are too heavy or too light? (5) Reader journey: is there a clear entry point and satisfying conclusion?
Output: structural recommendations + reorganized outline if needed.")
```

**Output**: Structural assessment + recommendations.

### Stage 4: Assembly (zeus)

Zeus takes all three outputs and produces the final artifact:
- Applies athena's structural recommendations to calliope's draft
- Weaves in hermes' research where the draft is thin
- Resolves any conflicts between stages
- Ensures completeness (no gaps, no loose threads)
- Presents assembled output with revision notes

## Pipeline Flow

```
┌─────────────────────────────────────────────────┐
│                  THE FORGE                        │
├─────────────────────────────────────────────────┤
│                                                  │
│  ┌─────────┐                                    │
│  │  BRIEF  │ (creative brief from human)        │
│  └────┬────┘                                    │
│       │                                          │
│  ┌────▼────┐                                    │
│  │ hermes  │ Research + gather raw material      │
│  └────┬────┘                                    │
│       │ research brief                           │
│  ┌────▼────┐                                    │
│  │calliope │ Draft narrative from research       │
│  └────┬────┘                                    │
│       │ narrative draft                          │
│  ┌────▼────┐                                    │
│  │ athena  │ Design structure + reader journey   │
│  └────┬────┘                                    │
│       │ structural recommendations               │
│  ┌────▼────┐                                    │
│  │  zeus   │ Assemble final artifact             │
│  └────┬────┘                                    │
│       │                                          │
│  ┌────▼────┐                                    │
│  │ OUTPUT  │ → the communication gate (review pipeline)   │
│  └─────────┘                                    │
│                                                  │
└─────────────────────────────────────────────────┘
```

## Combined flow: create, then review

For publication-quality content, the creative pipeline creates, then the communication gate reviews:

```
THE FORGE (create)          THE CONCLAVE (review)
hermes → calliope →    →    hermes → aletheia →
athena → zeus               chiron → themis
```

This gives you: researched → well-written → well-structured → assembled → context-checked → fact-checked → strategically framed → exec-ready.

## Differences from the communication gate

| Aspect | The creative pipeline | The communication gate |
|--------|-----------|--------------|
| Purpose | CREATE content | REVIEW content |
| Direction | Forward (building) | Backward (catching) |
| Failure mode | Gaps in content | Errors in content |
| Pass/Fail | No gates (additive) | Hard gates (subtractive) |
| Output | Draft artifact | Approved artifact |
| When | Before you have content | After you have content |

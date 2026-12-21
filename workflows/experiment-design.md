---
agents:
  primary: galileo
  pipeline: galileo @design → [user approve] → galileo @execute → galileo @analyze → socrates @xd → report
date: 2026-07-29
type: workflow
acronym: XD
aliases:
- experiment design
- design experiment
- benchmark design
- rigorous experiment
- scientific benchmark
base_prompt: prompts/xd.md
tags:
- type/workflow
- scope/methodology
- status/active
pii: none
tier: quality
needs: []
description: Protocol, approval, execute, analyze, critique, report.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# XD: eXperiment Design

Full-rigor experiment design, execution, and analysis workflow. Use for controlled benchmarks, tool comparisons, and methodology that needs to be shareable and reproducible.

For quick A/B tests that don't need the full pipeline, use `@exp` instead.

## When to Use XD vs EXP

| Scenario | Use |
|----------|-----|
| Quick "is A faster than B?" check | @exp |
| Producing a shareable benchmark for a customer | **@xd** |
| Comparing tools with multiple metrics | **@xd** |
| Any experiment where bias could invalidate conclusions | **@xd** |
| Results will be cited in presentations or reports | **@xd** |

## Pipeline

```
Step 1: Clarify → Step 2: Design (galileo @design) → Step 3: Approve (user gate)
→ Step 4: Execute (galileo @execute) → Step 5: Analyze (galileo @analyze)
→ Step 6: Critique (socrates @xd) → Step 7: Report → Step 8: Archive
```

## Procedure

### Step 1: Clarify the Research Question

Ask the user:
- What are you comparing? (tools, approaches, configurations)
- What do you want to know? (faster? cheaper? better quality? all of the above?)
- Who is the audience? (internal team, customer, public)
- What's the decision this informs? (buy tool A vs B, recommend approach X)

If the user provides a complete brief, skip to Step 2.

### Step 2: Design Protocol (galileo @design)

Delegate to galileo in @design mode:
```
use_subagent(agent_name="galileo", query="@design: {research question and context from Step 1}")
```

Galileo produces: `experiments/{name}/protocol.yaml`

Present the protocol to the user. Key sections to highlight:
- Hypothesis (H₁ and H₀)
- Variables (what's controlled, what's measured)
- Bias mitigations
- Metrics and measurement methods
- Budget constraints

### Step 3: User Approval Gate (MANDATORY)

**DO NOT PROCEED without explicit user approval.**

Present protocol summary and ask:
- "Protocol ready. Approve to execute, or request changes?"
- If changes requested: return to Step 2 with feedback
- If approved: update experiments/{name}/status.yaml → approved

### Step 4: Execute Protocol (galileo @execute)

Delegate to galileo in @execute mode:
```
use_subagent(agent_name="galileo", query="@execute: Run protocol at experiments/{name}/protocol.yaml")
```

Galileo executes each procedure step, captures metrics, writes raw data.

After execution:
- Verify status.yaml shows stage=executed
- Verify raw data exists in experiments/{name}/raw/
- Commit raw data: `git add experiments/{name}/raw/`

### Step 5: Analyze Results (galileo @analyze)

Delegate to galileo in @analyze mode:
```
use_subagent(agent_name="galileo", query="@analyze: Analyze experiments/{name}/ per protocol")
```

Galileo produces: `experiments/{name}/analysis.md`

### Step 6: Methodology Critique (socrates @xd)

Delegate to socrates in @xd mode:
```
use_subagent(agent_name="socrates", query="xd critique: Review protocol and results at experiments/{name}/")
```

Socrates produces: methodology critique with verdict (RIGOROUS / NEEDS_REVISION / FLAWED)

- If RIGOROUS: proceed to Step 7
- If NEEDS_REVISION: apply fixes to analysis, re-run Step 5 if needed
- If FLAWED: return to Step 2 (redesign required. Present critique to user)

### Step 7: Assemble Report

Zeus assembles the final report from:
- Protocol (from step 2)
- Raw data summary (from step 4)
- Analysis (from step 5)
- Methodology critique (from step 6)

Write to: `experiments/{name}/report.md`

Report format (from experimental-methodology.md):
1. Abstract
2. Hypothesis
3. Method
4. Results (tables, all metrics)
5. Discussion (effect sizes, practical significance)
6. Limitations
7. Conclusion
8. Appendix (raw data references, environment)

### Step 8: Archive & Commit

- Update status.yaml → complete
- `git add experiments/{name}/`
- Present report to user
- Ask: "Share this? (chat, email, the docs store)"

## Failure Handling

| Failure | Action |
|---------|--------|
| Galileo @execute step fails | Follow protocol's failure_handling (retry_once, skip_and_note, abort) |
| Budget exceeded during execution | Complete current step, then stop. Analyze available data. |
| Socrates verdict = FLAWED | Return to Step 2. User decides whether to redesign or abandon. |
| Mid-pipeline session loss | Resume from status.yaml (last completed stage). |

## File Structure

```
experiments/{name}/
├── protocol.yaml      # Written by galileo @design (Step 2)
├── status.yaml        # Stage tracking (updated each step)
├── raw/               # Written by galileo @execute (Step 4)
│   ├── metrics.json
│   ├── {tool-a}-output/
│   └── {tool-b}-output/
├── analysis.md        # Written by galileo @analyze (Step 5)
├── critique.md        # Written by socrates @xd (Step 6)
└── report.md          # Assembled by zeus (Step 7)
```

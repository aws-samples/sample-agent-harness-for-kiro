---
date: 2026-07-29
type: kiro-prompt
acronym: XD
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# XD: eXperiment Design

**Aliases**: experiment design, design experiment, benchmark design, rigorous experiment, scientific benchmark

**Trigger**: `@xd` or say any alias above.

Design and execute a rigorous controlled experiment with multi-agent pipeline. For quick A/B tests, use `@exp` instead.

```
Design and run a controlled experiment using the XD pipeline:

## STEP 1: CLARIFY
What are you comparing? What do you want to measure? Who is the audience?
Define the research question in one sentence.

## STEP 2: DESIGN (galileo @design)
Delegate to galileo to produce a protocol YAML:
- Hypothesis (H₁ specific and falsifiable, H₀ stated)
- Variables (independent, dependent, controlled, confounders)
- Design type (within-subjects for tool comparisons)
- Metrics (all pre-defined with exact measurement methods)
- Bias mitigations (minimum 3, checked against 15-bias catalog)
- Procedure (numbered steps, reproducible)
- Analysis plan (defined BEFORE seeing results)
- Environment specification
- Budget constraints and failure handling

Output: experiments/{name}/protocol.yaml

## STEP 3: APPROVE (mandatory user gate)
Present protocol. Wait for explicit approval before execution.
No auto-run. This is the safety boundary.

## STEP 4: EXECUTE (galileo @execute)
Run protocol step-by-step. Record all metrics. Log failures.
Shell safety: 60s timeout, dir locked to experiments/, 50KB stdout cap.
Commit raw data before analysis (tamper-evident).

Output: experiments/{name}/raw/

## STEP 5: ANALYZE (galileo @analyze)
Pre-registered analysis only. All metrics reported (no cherry-picking).
Effect sizes, confidence levels, practical significance assessment.
Null results are results: report honestly.

Output: experiments/{name}/analysis.md

## STEP 6: CRITIQUE (socrates @xd)
Methodology review for bias, validity threats, reproducibility.
Verdict: RIGOROUS (proceed) | NEEDS_REVISION (fix) | FLAWED (redesign)

## STEP 7: REPORT
Assemble: Abstract, Hypothesis, Method, Results, Discussion, Limitations, Conclusion.
Write to experiments/{name}/report.md

## STEP 8: ARCHIVE
Commit all artifacts. Update status.yaml → complete.
Offer to share (chat, email, the docs store).
```

**Reference**: `brain/knowledgebases/quality/experimental-methodology.md` for protocol spec, bias catalog, reporting standards.
**Workflow**: `workflows/experiment-design.md` for full step-by-step with failure handling.

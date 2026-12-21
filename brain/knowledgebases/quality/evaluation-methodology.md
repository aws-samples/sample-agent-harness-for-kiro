---
date: 2026-08-05
type: reference
tags:
  - type/reference
  - domain/methodology
  - tech/evaluation
  - theme/quality
  - status/active
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Evaluation methodology: gates before grades

> [source: general evaluation-design practice (gates before grades) | verified: 2026-08-05]

## What This Is

A reusable evaluation methodology for scoring AI-generated code. The patterns apply to ANY system that produces code outputs under controlled conditions, including benchmarks, agent evaluations, and automated modernization.

Its central idea: a weighted average can look excellent while one Critical flaw (for example an injection vulnerability or secrets in logs) makes the output unshippable. Binary VETO gates close that blind spot.

---

## Core Principle: Gates Before Grades

```
Binary gates (pass/fail) → THEN weighted scoring (1-5 scale)

If ANY gate fails → SCORE = 0 (regardless of how good other dimensions look)
```

This prevents the "great average, fatal flaw" pattern where high scores in 3 dimensions mask a Critical failure in 1 dimension.

---

## The 8-Part Evaluation Framework

### Part 0: Pre-Flight (Fail-Fast)
**Purpose**: Don't burn budget on evaluation if the environment is wrong.

Pattern:
```
Check environment → Check prerequisites → Check inputs → GATE: all pass?
If ANY fails → STOP. Fix environment. Do not proceed.
```

Applicable to benchmarks: verify repo cloned, tools installed, credentials valid BEFORE spending budget on runs.

### Part 1: Multi-Dimensional Quality Score (1-5 scale)
**Purpose**: Granular quality across orthogonal dimensions.

Pattern: 6 pillars × 4 checks each = 24 independent measurements on a 1-5 Likert scale.
- Each pillar scores independently (can be excellent in reliability but weak in security)
- Weighted average = overall health indicator
- Individual pillar scores guide targeted improvement

Scale definition (MUST be consistent):
| Score | Meaning |
|-------|---------|
| 5 | Exceeds: better than expected/original |
| 4 | Fully meets: production-ready, no gaps |
| 3 | Mostly meets: minor gaps, usable with small fixes |
| 2 | Partially meets: significant gaps, needs rework |
| 1 | Does not meet: stubs, missing, or wrong approach |

### Part 2: Architecture Gate (Binary)
**Purpose**: Structural correctness that cannot be scored on a continuum.

Pattern: 6 binary checks via automated commands (grep, find, count). ANY single failure = architecturally wrong, return to generation.

Key insight: These are CHEAP to run (milliseconds, grep-based) and catch fundamental errors before expensive manual evaluation begins.

### Part 3: Functional Gate (Binary)
**Purpose**: Does it work at all?

Pattern: Build succeeds + tests pass + all operations tested. Binary, no partial credit.

### Part 4: Weighted Scoring (Configurable)
**Purpose**: Quantitative quality with engagement-appropriate emphasis.

| Dimension | Brownfield (drop-in) | Greenfield | Benchmark |
|-----------|---------------------|------------|-----------|
| Architecture Alignment | 30% | 15% | 25% |
| Functional Completeness | 30% | 35% | 35% |
| Code Quality & Maintainability | 20% | 25% | 25% |
| Operational Readiness | 20% | 25% | 15% |

Key insight: Weights are NOT fixed. They adjust based on WHAT you're evaluating. A benchmark cares most about functional correctness; a customer delivery cares about integration compatibility.

### Part 5: Anti-Pattern Detection (Automatic FAIL)
**Purpose**: Catch known-fatal patterns instantly.

Pattern: A list of KNOWN BAD patterns detected via automated scan. Any single detection = score 0.

Anti-patterns are learned from past engagements:
- Each engagement lesson becomes a new anti-pattern check
- Checks are codified as grep/find commands (executable, not subjective)
- The anti-pattern list grows over time (learning flywheel)

### Part 6: Per-Operation Verification
**Purpose**: Every exposed interface actually works.

Pattern: For each operation → verify test exists → verify test sends realistic input → verify correct output → verify correlation preserved.

Rule: **Untested operations = FAIL to deliver.** No partial credit for "most operations work."

### Part 7+8: VETO Gates (Binary Override)
**Purpose**: Prevent false confidence from weighted averages.

```
VETO GATE PRINCIPLE:
  A system CAN score 5.0/5.0 on architecture, functionality, quality, and ops
  AND STILL FAIL if it has a single Critical security/compliance gap.

  Security is BINARY: it passes or it doesn't.
  No weighted average can rescue a Critical vulnerability.
```

VETO checks are a separate list of Critical items. If ANY Critical check fails:
- Final score = 0
- Label: "SECURITY VETO" or "COMPLIANCE VETO"
- No amount of excellence elsewhere compensates

---

## Scoring Formula

```
FINAL SCORE = Weighted Score (Part 4)
  IF AND ONLY IF ALL gates pass:
    - Part 0: pre-flight (all checks green)
    - Part 2: architecture gate (all binary checks)
    - Part 3: functional gate (build + tests + coverage)
    - Part 5: anti-patterns (zero detected)
    - Part 6: per-operation verification (all tested)
    - Part 7: security VETO (all Critical pass)
    - Part 8: compliance VETO (all Critical pass)

  If ANY gate fails → SCORE = 0
```

Delivery threshold:
| Score | Decision |
|-------|----------|
| ≥ 4.0 | Ready for delivery / production |
| 3.5 - 3.9 | Acceptable for POC/workshop (document gaps) |
| 3.0 - 3.4 | Needs improvement before delivery |
| < 3.0 | Fundamentally incomplete |

---

## Experiment Design Patterns

### A/B Comparison Framework

A template for controlled tool/method comparisons:

**Variable Control Table** (ALWAYS document before running):

| Variable Type | Examples | Purpose |
|--------------|---------|---------|
| Independent | Treatment/control condition | What you're testing |
| Dependent | Score, time, cost, operations discovered | What you're measuring |
| Controlled | Same source, same tools, same evaluator | What must be identical |
| Confounders | Non-determinism, fatigue, temporal | What might invalidate results |

**Wave Execution Strategy** (so one failure does not sink the whole run):
```
Wave 0 (pilot): 1 task, cheapest conditions only (~5% of budget)
  → Validates: pipeline works, difficulty calibrated, no floor/ceiling
Wave 1: Full conditions on strongest-signal comparison (~40% of budget)
  → Validates: effect exists, direction clear, cost projection accurate
Wave 2: Remaining conditions (~55% of budget)
  → Full dataset for publication-quality statistics
```

### XD Protocol Structure

A formal protocol (as designed by the experiment-design agent, galileo):

```yaml
experiment:
  research_question: "Does X improve Y?"
  hypotheses:
    H1: "Treatment > Control by ≥ 0.3 (minimum practical significance)"
    H0: "No meaningful difference (≤ 0.3)"
  variables:
    independent: {what you manipulate}
    dependent:
      primary: [main outcome measure]
      secondary: [supporting measures]
    controlled: [everything held constant]
    confounders:
      - name, threat, mitigation for each
  design:
    type: "within-subjects A/B" or "between-subjects factorial"
    manipulation_check: "How to verify treatment was actually applied"
    minimum_effect_size: 0.3 (or relevant threshold)
```

Key additions vs a simple A/B:
- **Manipulation check**: Verify the treatment was actually applied (not assumed)
- **Confounders**: Name them explicitly, document mitigations
- **Minimum effect size**: Pre-define what "meaningful" means (prevents post-hoc rationalization)

---

## Automated Evaluation (The Checklist Script Pattern)

An evaluation checklist script turns subjective criteria into executable checks:

```bash
# Pattern: gate_pass/gate_fail with automated detection
count_matches() { grep -rn "$1" "$2" 2>/dev/null | wc -l | tr -d ' '; }

# Architecture check (synthetic example): no SQL built by string concatenation
RAW_SQL=$(count_matches "execute(\"SELECT .* +" "$TARGET/src/")
if [ "$RAW_SQL" -eq "0" ]; then
  gate_pass "No string-built SQL (parameterized queries only)"
else
  gate_fail "Found $RAW_SQL string-built SQL call(s): use parameterized queries"
fi
```

**Philosophy**: Every subjective criterion that CAN be automated SHOULD be automated. This:
- Eliminates evaluator variance (same check, same result, every time)
- Runs in milliseconds (pre-filters before expensive LLM judgment)
- Builds a growing library of known-bad patterns (a learning flywheel)

---

## Key Principles

### 1. Self-assessment bias
- A builder's own score and the consumer's implicit score can diverge sharply, usually on a
  dimension nobody measured.
- **Rule**: Share the scoring framework with the consumer BEFORE running. Let them modify criteria.

### 2. The weighted-average trap
- A high average can hide a Critical security or compliance gap.
- **Rule**: VETO gates. Security is binary. No average rescues a Critical.

### 3. Tests are not correctness
- Generated code can compile with passing tests that only check "the app starts".
- **Rule**: Verify WHAT tests assert, not just that they pass.

### 4. Anti-patterns grow from failures
- Every failure becomes a new automated check; the list is a LIVING DOCUMENT.
- **Rule**: After every failure, add the detection to the checklist so future runs catch it.

### 5. Cost controls prevent waste
- Paid runs are wasted by config errors a pre-flight check would catch (oversized inputs, resume
  semantics that differ from a fresh run, cumulative limit flags).
- **Rule**: Record every wasted run and its cause, then add a pre-flight check for it.

---

## Applying to Benchmarks (Cross-Domain Mapping)

| Evaluation concept | Benchmark equivalent |
|-------------------|---------------------|
| Part 0: Pre-flight | Verify repo cloned, tools installed, credentials valid |
| Part 1: WAF pillars (24 checks) | LLM-as-Judge rubric (6 dimensions × scoring guide) |
| Part 2: Architecture gate (binary) | Automated AST/grep checks on generated code |
| Part 3: Functional gate | Tests pass (our existing correctness metric) |
| Part 4: Weighted scoring | Judge dimension weights (configurable per task type) |
| Part 5: Anti-patterns | Known-bad code patterns detected automatically |
| Part 7: Security VETO | If code has obvious security flaw → quality = 0 |
| Wave execution | Pilot → signal → full run |
| Variable control table | Conditions.yaml + protocol documentation |
| Manipulation check | Verify bare wrapper actually removed steering |

---

## Related

- [[experimental-methodology]]: experiment design (complements this)
- [[review-teams]]: the review councils that apply gates and scores

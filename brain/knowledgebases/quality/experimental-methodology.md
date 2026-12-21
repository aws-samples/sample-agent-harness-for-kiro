---
date: 2026-07-29
type: reference
tags:
  - type/reference
  - scope/methodology
  - status/active
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Experimental Methodology

Reference knowledge base for designing, executing, and analyzing controlled experiments. Used by galileo, the experiment-design agent (@design, @execute, @analyze modes), and socrates (@xd mode).

## The Scientific Method (5-Step Framework)

### Step 1: Define Variables

| Variable Type | Definition | Example (Tool Benchmark) |
|---------------|-----------|--------------------------|
| **Independent** | What you deliberately change | AI coding tool (Kiro vs Claude Code) |
| **Dependent** | What you measure | Time, cost, correctness, quality |
| **Controlled** | What you keep constant | Task prompt, starting code, hardware, model tier |
| **Confounding** | Hidden variables that may explain results | Tool familiarity, API latency, time of day |
| **Extraneous** | Variables that add noise but don't bias | Room temperature, background processes |

### Step 2: Formulate Hypothesis

Format: "If we [change X], then [Y will happen], because [reasoning]."

- **H₁ (Alternative)**: States the expected effect (directional or non-directional)
- **H₀ (Null)**: States no effect exists (what you try to disprove)
- **Testable**: Must be falsifiable with measurable outcomes
- **Specific**: Avoid vague predictions ("will be better" → "will complete 30% faster")

### Step 3: Design Treatments

- **Treatment levels**: How many variants of the independent variable?
- **Treatment range**: How widely do variants differ?
- **Treatment granularity**: Categorical (A vs B) or continuous (1-10 scale)?
- **Control group**: Baseline with no intervention (or standard approach)

### Step 4: Assign Subjects to Groups

| Design Type | Description | When to Use |
|-------------|-------------|-------------|
| **Between-subjects** | Each subject gets ONE treatment | When treatments contaminate (can't un-learn) |
| **Within-subjects** | Each subject gets ALL treatments | When subjects are scarce (tools, not people) |
| **Repeated measures** | Within-subjects measured over time | Longitudinal studies |
| **Counterbalanced** | Alternate treatment order across runs | Mitigate order effects |

For AI tool benchmarks: **within-subjects repeated-measures** is standard (same tasks given to all tools).

### Step 5: Measure Dependent Variables

- **Operational definition**: Exactly how each metric is captured (tool, method, units)
- **Reliability**: Would re-measurement give same result? (inter-rater, test-retest)
- **Validity**: Does the measurement actually capture what you claim?
- **Precision**: Significant digits, measurement resolution

## Four Pillars of Experimental Design

### 1. Replication
- Run each treatment multiple times (minimum 3 for statistical power)
- Distinguishes real effects from random variation
- Report: mean, standard deviation, confidence interval

### 2. Randomization
- Randomize treatment order to prevent order effects
- Randomize which tool goes first per task
- Use `python3 -c "import random; random.shuffle([...])"` for randomization

### 3. Blocking
- Group experimental units by known confounders
- Run all treatments within each block
- Example: block by task complexity (easy/medium/hard), run both tools within each block

### 4. Sample Size (Power)
- Larger samples → more confidence in results
- For tool benchmarks: minimum 5 tasks per complexity level
- Effect size > 20% difference is practically significant for tool comparisons
- For N < 30: use non-parametric tests (Mann-Whitney, Wilcoxon)

## Bias Catalog

| # | Bias | Definition | Detection | Mitigation |
|---|------|-----------|-----------|------------|
| 1 | Confirmation bias | Seeing what you expect to see | Pre-register hypothesis before seeing results | Protocol-first design |
| 2 | Tool familiarity | Better results with familiar tool | Check: are prompts tool-optimized? | Zero-shot prompts, no tool-specific syntax |
| 3 | Prompt overfitting | Prompts designed to favor one tool | External reviewer checks prompts | Natural language, no hints |
| 4 | Cherry-picking | Reporting only favorable results | Pre-define ALL metrics before running | Protocol YAML with complete metrics list |
| 5 | P-hacking | Running many tests until one is significant | Pre-register analysis plan | Fixed analysis plan in protocol |
| 6 | Survivorship bias | Only measuring successful runs | Count failures and timeouts as data | Record ALL runs including failures |
| 7 | Order effects | First tool benefits from learning | Counterbalance order | Alternate which tool runs first |
| 8 | Hawthorne effect | Subjects behave differently when observed | N/A for AI tools | Only relevant for human subjects |
| 9 | Model tier confound | Comparing different model capabilities | Check: are both tools using same model class? | Force same model tier via CLI flags |
| 10 | Environmental variation | Network, load, time-of-day effects | Check variance across runs | Same time, sequential, note anomalies |
| 11 | Measurement bias | Inconsistent measurement method | Check: is measurement automated? | Automate all metrics capture |
| 12 | Selection bias | Non-representative task selection | Check: do tasks cover the claimed domain? | Stratified task selection by complexity |
| 13 | Anchoring | First result influences interpretation | Check: was analysis plan written before results? | Pre-registered analysis plan |
| 14 | Regression to mean | Extreme first result followed by average | Multiple runs | Report mean ± std across replications |
| 15 | Publication bias | Only sharing positive results | Share ALL results including null findings | Commit to publishing regardless of outcome |

## Protocol YAML Specification

```yaml
experiment:
  name: "{kebab-case-name}"
  date: "YYYY-MM-DD"
  researcher: "{alias}"
  version: 1  # increment on protocol changes
  status: "draft|approved|executing|analyzing|complete|failed"

hypothesis:
  h1: "Directional prediction with specific measurable outcome"
  null: "No effect statement"
  rationale: "Why you expect h1 to be true"

variables:
  independent:
    - name: "{what you change}"
      levels: ["level1", "level2"]
      type: "categorical|continuous"
  dependent:
    - name: "{what you measure}"
      unit: "{measurement unit}"
      measurement_method: "{how exactly this is captured}"
  controlled:
    - name: "{what stays constant}"
      method: "{how you enforce constancy}"
  confounders:
    - name: "{potential confound}"
      threat: "{how it could bias results}"
      mitigation: "{how you address it}"

design:
  type: "between-subjects|within-subjects|repeated-measures"
  subjects: ["subject1", "subject2"]
  treatments: {count}
  replications: {count per treatment}
  counterbalancing: "{strategy}"
  blocking: "{strategy or 'none'}"

environment:
  hardware: "{machine spec}"
  os: "{OS version}"
  runtime: "{language version, dependencies}"
  network: "{connectivity requirements}"
  isolation: "{how runs are isolated}"

metrics:
  primary:
    - name: "{main metric}"
      unit: "{unit}"
      measurement: "{exact method}"
      significance_threshold: "{what counts as meaningful difference}"
  secondary:
    - name: "{supporting metric}"
      unit: "{unit}"
      measurement: "{exact method}"

procedure:
  - step: 1
    action: "{what to do}"
    timing: "counted|not_counted"
    output: "{what this step produces}"
  # ... more steps

analysis_plan:
  tests: ["descriptive stats", "effect size", "confidence interval"]
  visualization: ["comparison table", "bar chart"]
  significance: "{threshold, e.g., >20% practical difference}"
  reporting: "Report ALL metrics regardless of outcome"

budget:
  max_duration: "{total time budget}"
  max_cost: "{token/dollar budget}"
  abort_conditions: ["budget exceeded", "environment changed mid-run"]

failure_handling:
  on_step_failure: "retry_once|skip_and_note|abort"
  on_budget_exceeded: "complete_current_then_stop|abort_immediately"
  partial_results: "analyze_available|discard"

reporting:
  format: "markdown"
  sections: ["Abstract", "Hypothesis", "Method", "Results", "Discussion", "Limitations", "Conclusion", "Appendix"]
  audience: "{who will read this}"
  shareable: true|false
```

## Reporting Standards

### Required Sections

1. **Abstract**: One paragraph summary (hypothesis, method, key finding)
2. **Hypothesis**: H₁ and H₀ stated before results
3. **Method**: Reproducible description (protocol reference)
4. **Results**: Data tables, all metrics (not just favorable ones)
5. **Discussion**: Interpretation, effect sizes, practical significance
6. **Limitations**: What could invalidate these results
7. **Conclusion**: Does evidence support H₁? With what confidence?
8. **Appendix**: Raw data, environment details, protocol YAML

### Reporting Rules

- Report ALL pre-registered metrics (no cherry-picking)
- Include effect sizes, not just "better/worse"
- State confidence level (how many replications, variance)
- Distinguish statistical significance from practical significance
- Acknowledge limitations honestly
- Include reproducibility instructions

## SE-Specific Adaptations

### AI Tool Benchmarking

- **Subjects**: AI tools (not human participants, no ethics board needed)
- **Design**: Within-subjects (same tasks to all tools)
- **Key confounders**: Model tier, permission model, prompt specificity, tool familiarity
- **Replication strategy**: Multiple tasks per complexity level (acts as replication)
- **Cost measurement**: Token counts × price-per-token (exact, not estimated)
- **Quality measurement**: Automated where possible (tests pass, lint score)

### Software Quality Experiments

- **Metrics**: Lines changed, cyclomatic complexity, test coverage, lint warnings
- **Automation**: Script all measurements (no manual scoring for reproducibility)
- **Environment**: Pin versions, use containers or conda envs for isolation

## Integration Points

- **EXP prompt** (`@exp`): Lightweight single-agent experiments. Use for quick A/B. XD is for rigorous methodology.
- **socrates @xd**: Methodology critique mode. Reviews protocols for bias and validity threats.
- **metis/cassandra**: Experiment findings can feed into learning loop (future integration, v2).

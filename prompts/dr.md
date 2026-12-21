---
date: 2026-03-20
type: kiro-prompt
acronym: DR
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Dev Roadmap (Comprehensive) (DR)

**Aliases**: full dev plan, roadmap, development roadmap, thorough plan, build plan

**Trigger**: `@dr` or say any alias above.

Use for significant features or new projects that need a thorough, production-grade development plan with safety, testing, and standards enforcement.

```
Create a comprehensive development roadmap for {feature/project}. Follow this exact procedure:

PHASE 0 - INTEGRATION-FIRST PRINCIPLE (mandatory)
Before designing anything new, answer: can this be absorbed into an existing system?
- A new field in an existing YAML template > a new template
- A new step in an existing workflow > a new workflow
- A new function in an existing module > a new module
- A new sub-command in an existing workflow > a new workflow
- A behavioral rule in steering > a new tool
Only create new standalone components when existing systems genuinely cannot absorb the concept. Justify any new file/workflow/tool against this principle.

PHASE 1 - PRE-BUILD VERIFICATION (mandatory -- do not skip or abbreviate)
Run the Pre-Build Verification Protocol. Report findings before proceeding to Phase 2.
1. SEARCH: grep/code-search for function names, class names, key terms related to this task across the entire project. Read matching files (not just filenames). Check utils/, workflows/, config/, tests/, docs/, brain indexes.
2. TRACE: For anything found -- is it imported? Called? Wired into a workflow or pipeline? Referenced in steering or agent config? Classify each as ACTIVE (used), ORPHANED (exists but not wired), or MISSING (not found).
3. GIT HISTORY: `git log --all --oneline --grep="<task keywords>"` + `git log --oneline -20` for recent commits. Read session summaries (docs/session-summary-*.md) for related work.
4. VERIFY STILL NEEDED: Cross-reference against backlog completed section, the task list completed items, and recent session work. If the task is already DONE: mark complete with evidence and skip remaining phases.
5. MAP INTEGRATION SURFACE: List every existing file this task will touch or must interoperate with. Read each file to understand current state. Identify contracts, interfaces, and data formats that must be preserved.
6. INTEGRATION HEALTH: For each public function in files this task touches, classify as ACTIVE (called), ORPHANED (exists but not wired), or INTERNAL (same-file only). Flag disconnected pipelines: output written but never read, function built but never invoked. Check for circular dependencies.
7. DOCUMENTATION AUDIT: Check if README, steering, and docs/ accurately describe the components this task modifies. Flag any doc that will become stale after implementation.
8. TEST BASELINE: Run existing tests (pytest or project-specific). Record pass/fail state BEFORE making any changes. Pre-existing failures must be noted, not masked by new work.
- Present findings: what exists, what's orphaned, what's missing, what files will be touched, integration health, doc staleness, test baseline status.
- If the task is partially done, propose: enhance existing code vs rebuild. Prefer enhancement.

PHASE 2 - ARCHITECTURE & DESIGN
- Define the component architecture (mermaid diagram required)
- Specify data flow: inputs, transformations, outputs, storage
- Define interfaces/contracts between components
- Identify failure modes and how each is handled
- Document configuration: what is hardcoded vs configurable vs env-var vs secret

PHASE 2.5 - EXPERT REVIEW (mandatory for M/L effort, recommended for S)
After architecture design, delegate to expert agents for hardening. This is a 3-step process:

Step A: Skeptic Steelman + Challenge:
- use_subagent(agent_name="socrates", query="steelman then challenge: {Phase 2 architecture output}")
- The skeptic will FIRST build the strongest case for the design (steelman), THEN find weaknesses that survive even the best interpretation. This catches blind spots that a direct challenge misses.

Step B: Critical Review of Skeptic Output:
- Do NOT accept skeptic findings wholesale. For each finding, evaluate:
  - Is this a REAL gap or a theoretical concern that doesn't apply to our context?
  - Does the recommended fix justify its complexity/effort?
  - Would the fix introduce new risks or trade-offs?
- Classify each skeptic finding as: ACCEPT (incorporate), ACKNOWLEDGE (valid but defer), REJECT (not applicable, state why)
- Present the filtered findings to the user with your reasoning.

**SCOPE-CUT AUTHORITY (CRITICAL: critics propose, they do NOT decide):**
- A critic (socrates/skeptic/any reviewer) may PROPOSE cutting or de-scoping planned work, but has
  NO authority to actually cut it. Its output is advisory.
- The orchestrator MUST critically evaluate each proposed cut on its own merits: agree, reject, or
  reframe: and must NOT rubber-stamp the critic ("the skeptic said cut X so X is cut" is a FAILURE).
- Any decision that REMOVES potentially-useful work from the roadmap is the USER's alone. Present
  proposed cuts as a table (item | critic's rationale | your independent assessment | recommend keep/cut)
  and WAIT for the user to decide. Never silently drop scope.
- When in doubt, KEEP the item (as PARKED/deferred, still visible) rather than CUT it (removed). A
  parked item the user can revive is safe; a silently-cut item is lost work.
- This applies to subagent review pipelines too: a synthesis stage must not "incorporate the critic's
  cuts": it must surface them for user decision.
- Why: every proposed cut reaches you as a decision, so a synthesis stage keeps the full scope
  visible and you choose what to remove.

Step C: Selective WAR Pillar Check:
- use_subagent(agent_name="athena", query="review: {Phase 2 architecture output}")
- The WAR agent will auto-select 2-3 relevant pillars based on the design's nature.
- For infrastructure/AWS designs: WAR findings are primary.
- For internal tools/scripts: WAR runs in "internal" mode, translating cloud concepts to software engineering equivalents.
- Merge WAR findings with skeptic findings. Deduplicate. Present unified improvement list.

IF building agentic system: also use_subagent(agent_name="prometheus", query="review agent architecture: {Phase 2 output}")

Present all expert feedback with your critical assessment. Revise design where findings are accepted.

PHASE 3 - SAFETY & SECURITY REVIEW
- Secrets management: no hardcoded keys, use secrets/ or env vars or AWS Secrets Manager
- IAM: least-privilege policies, no wildcard resources
- Data handling: PII detection, no customer data in logs, placeholder substitution
- Rate limiting: API call budgets, backoff strategies, circuit breakers
- Dependency health: check for outdated or vulnerable packages, verify lockfiles committed
- Blast radius: what breaks if this component fails? Can it corrupt the brain? Can it send unintended messages?
- Rollback plan: how to undo if something goes wrong
- Cost implications: estimated AWS cost per run, monthly projection

PHASE 4 - PHASED IMPLEMENTATION PLAN
For each phase:
- Tasks sized to <200 lines each, with clear acceptance criteria
- Dependencies between tasks (what must be done first)
- Complexity estimate: S/M/L
- Risk level: low/medium/high with mitigation

PHASE 4.5 - VERIFICATION GATES (mandatory)
After EACH implementation phase (or after all of Phase 4 for small builds), run the VG workflow: see `verification-gate`.
- For multi-phase builds with integration points: run VG after EACH phase before proceeding to the next.
- For single-phase builds: run VG once after Phase 4 completes.
- Scope auto-detects (local vs deploy): override with `VG local` or `VG deploy` if needed.
- All gates must PASS before proceeding. Fix failures before moving on.
- The 10-gate ladder: Built → Tested → Validated → Wired → Documented → Committed → Pushed → Integrated → Deployed → Verified Live.
- Local-only work skips gates 8-10. Quick changes can use `VG quick` (Built, Wired, Committed, Pushed).

PHASE 5 - TESTING STRATEGY
For each component:
- Unit tests: pure logic, mocked dependencies, edge cases
  - Minimum: happy path + error path + boundary conditions
  - Location: tests/ folder, pytest, naming convention test_{module}.py
- Integration tests: real API calls with test data
  - Scope: verify MCP tool calls return expected shapes
  - Guard: use test/sandbox resources where possible
- Live validation: end-to-end with real data
  - Human-in-the-loop gate before any write operation (chat, email, the task tracker, the docs store)
  - Dry-run mode: log what WOULD happen without executing
  - Canary: run once manually, verify output, then automate
- Regression: what existing tests need updating?

PHASE 6 - OBSERVABILITY & MAINTENANCE
- Logging: structured, to logs/ folder, include timestamps and source
- Health checks: how do we know this is working? (brain-health.md integration)
- Monitoring: alerts for failures (the scheduler notification, chat, email)
- Documentation: update README, steering, brain index, common-prompts if applicable

Present the full plan with estimated total effort. Include a traceability matrix:

| Component | Requirement | Design | Implemented | Tested | Documented | Gap |
|-----------|-------------|--------|-------------|--------|------------|-----|

Wait for approval before building.
```

**IMPORTANT**: Always write the plan to `docs/{feature-name}-plan.md` before presenting. Plans exist as documents, not just chat messages.

**Self-contained check (Goldfish)**: before marking the plan ready, run it through the
Goldfish gate: `python3 utils/goldfish_gate.py docs/{feature-name}-plan.md` (deterministic:
hard-fails on placeholders/missing refs) and, for a plan someone else must act on cold, the
live comprehension pass (`--prompt` → `use_subagent(benchmark-bare)` → score). A plan isn't
ready until it's Goldfish-clean (advisory on comprehension gaps; hard-fail only on the
deterministic class). See VG Gate 5.5.

---

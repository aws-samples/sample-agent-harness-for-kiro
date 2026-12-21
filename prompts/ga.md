---
date: 2026-03-25
type: kiro-prompt
acronym: GA
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Gap Analysis (GA)

**Aliases**: gap analysis, project review, health check, audit project, what's missing, full review, project audit

**Trigger**: `@ga` or say any alias above.

Comprehensive project completeness review. Works on any project: phases auto-skip when not applicable (no frontend? skip Phase 7. No infra? skip Phase 9). Be thorough and honest. The goal is an accurate picture, not a flattering one.

```
Review {project} in detail and produce a structured gap analysis. Follow this exact procedure:

PHASE 1 - REQUIREMENTS & USE CASES
- Read .kiro/steering/ (or .kiro/specs/) for requirements.md, design.md, tasks.md
- Read any workspace-level steering.md
- Search for use cases, user stories, acceptance criteria (in specs/, docs/, or README)
- For each requirement: confirm whether a matching design element exists
- For each design element: confirm whether a matching task exists
- For each task: confirm status (complete, in-progress, not started, blocked)
- For each use case or user story: confirm it has implementation AND test coverage
- Flag requirements with no use case, and use cases with no requirement (orphans)

PHASE 2 - DOCUMENTATION AUDIT
- Read every file in docs/
- Compare documented features against actual code (grep, read source)
- Flag any doc that describes something not yet implemented
- Flag any implemented feature missing from docs
- Check README accuracy: does it match what actually exists?
  - Are setup instructions correct and complete?
  - Are architecture diagrams current?
  - Are all CLI commands/flags documented?
  - Are environment variables and config options listed?
- Check for CHANGELOG, CONTRIBUTING, LICENSE if appropriate

PHASE 3 - BACKLOG & INBOX
- Check for backlog.md, TODO lists, inbox items, enhancement plans
- List all open items with priority and staleness (days since last update)
- Flag items older than 14 days without progress
- Check issue trackers if referenced (the task tracker, GitHub Issues, etc.)
- Identify items that are done but not marked done

PHASE 4 - IMPLEMENTATION AUDIT
- Walk the directory tree, list all source files and their purpose
- For each major component: is it complete, partially built, or stubbed?
- Check for TODO/FIXME/HACK/XXX comments in code
- Verify all imports resolve (no broken references)
- Check entrypoints: do all CLI flags, commands, and subcommands work?
- Check for dead code (functions/classes defined but never called)
- Check for hardcoded values that should be configurable
- Verify error handling: are exceptions caught or do they crash?

PHASE 5 - INTEGRATION ANALYSIS
- Map the data flow: what produces data, what consumes it, are all connections live?
- For each module/utility: is it imported and called by at least one orchestrator, workflow, or entrypoint?
- Classify each public function as: ACTIVE (called), ORPHANED (exists but not wired), INTERNAL (called within same file)
- Check for disconnected pipelines: output written to file but never read, function built but never invoked
- Verify cross-module contracts: does the output format of A match the expected input of B?
- Check for circular dependencies or fragile coupling
- Verify automation wiring: are scheduled/hook-triggered functions actually registered?
- Flag any "built but not wired" components: these are integration debt

PHASE 6 - LOGGING & OBSERVABILITY
- Check for logging standards: structured (JSON) vs unstructured, consistent format across modules?
- Check log locations: are all logs written to a known directory (e.g., logs/)?
- Check error handling: are exceptions logged or silently swallowed (bare except: pass)?
- Check log levels: are errors, warnings, and info distinguished?
- Check for observability hooks: metrics, health checks, cost tracking, tool observation
- Check for log rotation or size management (are logs growing unbounded?)
- Check for audit trails on high-stakes operations (email sends, task closures, deployments)
- Verify health check coverage: can you tell if the system is working without manual inspection?

PHASE 7 - WEB FRONTEND (skip if no frontend)
- Identify frontend framework and structure (React, Vue, static HTML, etc.)
- Check if UI matches design docs or mockups
- Verify all routes/pages render without errors
- Check accessibility basics: alt text, ARIA labels, keyboard navigation, color contrast
- Check responsive design: does it work at mobile/tablet/desktop widths?
- Verify forms have validation and error states
- Check loading states and empty states
- Flag any console errors or warnings

PHASE 8 - API & CONTRACT SURFACE (skip if no API)
- Check for OpenAPI/Swagger specs, GraphQL schemas, or API docs
- Compare spec against actual endpoints (are all documented routes implemented?)
- Check for undocumented endpoints (implemented but not in spec)
- Verify request/response schemas match implementation
- Check error responses: are they consistent and informative?
- Check authentication/authorization on all endpoints
- Flag any endpoints with no input validation

PHASE 9 - INFRASTRUCTURE & DEPLOYMENT (skip if no infra)
- If AWS: check deployed state (cloudformation list-stacks, cdk diff, etc.)
- Compare deployed state against design docs
- Check for orphaned resources (deployed but not in design)
- Check for designed but undeployed components
- Verify resource tagging compliance
- Check CI/CD pipeline: does it exist, is it green, does it auto-deploy?
- Check for IaC drift (manual changes not in code)
- Verify environment parity (dev/staging/prod config differences)

PHASE 10 - SECURITY & DEPENDENCIES
- Check for secrets in code (API keys, passwords, tokens in source)
- Verify .gitignore covers sensitive files (.env, credentials, etc.)
- Check dependency freshness: are there outdated or vulnerable packages?
- Check IAM policies if applicable: least privilege?
- Check for dependency pinning (lockfiles present and committed?)
- Flag any known CVEs in dependencies if detectable

PHASE 11 - TEST COVERAGE
- List all test files and what they cover
- Run tests if possible, report pass/fail with output
- Identify components with zero test coverage
- Check for stale tests (testing code that has changed)
- Check for integration tests vs only unit tests
- Verify test data is realistic (not just happy path)
- Check if CI runs tests automatically

PHASE 12 - WEB REPORT / DASHBOARD (skip if none)
- Check for any hosted report, dashboard, or status page
- Verify it loads and displays current data
- Check data freshness (when was it last updated?)
- Verify all links and navigation work
- Check if it accurately reflects project state

PHASE 13 - REPORT
Present findings as a traceability matrix:

| Component | Requirement | Use Case | Design | Implemented | Tested | Deployed | Documented | Gap |
|-----------|-------------|----------|--------|-------------|--------|----------|------------|-----|

Then provide:
1. CRITICAL gaps: blocking, broken, or high-risk (must fix)
2. MAJOR gaps: incomplete but functional, or missing coverage (should fix)
3. MINOR gaps: polish, docs, nice-to-have (fix when convenient)
4. Positive findings: things done well, worth noting
5. Recommended next steps: prioritized action list with effort estimates (S/M/L)
6. Overall health verdict: RED / YELLOW / GREEN with one-line justification

PHASE 14 - EXPERT HARDENING (mandatory)
After generating the Phase 13 report, run expert agents to find what the checklist missed:

Step A: Skeptic Steelman:
- use_subagent(agent_name="socrates", query="steelman: {Phase 13 report summary + top 5 positive findings}")
- The skeptic will build the strongest case for the project, then find weaknesses that survive even the best interpretation.
- This catches blind spots in YOUR gap analysis: things you rated as "positive" that actually have hidden risks.

Step B: Critical Review:
- For each skeptic finding: ACCEPT, ACKNOWLEDGE, or REJECT with reasoning.
- Do not inflate the gap list with theoretical concerns. Only accept findings that represent real risk.
- **SCOPE-CUT AUTHORITY**: a critic may PROPOSE cutting planned/useful work but may NOT decide it.
  The orchestrator independently evaluates each proposed cut; any scope REMOVAL is the USER's decision.
  Present proposed cuts (item | critic rationale | your assessment | recommend) and wait. Prefer PARK
  (visible, revivable) over CUT (lost). Never let a synthesis stage silently drop scope.

Step C: Selective WAR Pillars:
- use_subagent(agent_name="athena", query="internal: {project name}: {1-paragraph architecture summary}")
- The WAR agent auto-selects relevant pillars. For most projects: OPS (observability) + SEC (secrets/auth) + REL (backup/recovery).
- Merge any HRIs into the CRITICAL gaps list. Merge MRIs into MAJOR gaps.

Step D: Synthesize:
- Present a final "Expert Findings" section after the Phase 13 report:
  - What did the experts find that the checklist missed?
  - Which Phase 13 findings were confirmed/strengthened by expert review?
  - Any new CRITICAL or MAJOR gaps surfaced?
- Update the overall health verdict if expert findings change the assessment.
```

---

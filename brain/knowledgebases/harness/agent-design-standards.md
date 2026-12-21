---
date: 2026-04-07
modified: 2026-05-05
type: reference
tags:
  - type/reference
  - scope/agents
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Agent Design Standards

Meta-document: HOW we design, build, and maintain the harness agents. Used by athena for agent reviews and by NPS workflow for scaffolding new project agents.

## Agent Architecture

### Two Agent Types

**Orchestrator** (zeus): Full tool access, delegates to specialists. Loaded via workspace steering + resources. No hardcoded prompt: behavior comes from steering files.

**Specialist** (calliope, socrates, etc.): Scoped tools, focused prompt, specific domain. Loaded via agent JSON with `prompt` field + `resources` + scoped `mcpServers`.

### Agent JSON Structure

```json
{
  "$schema": "https://raw.githubusercontent.com/aws/amazon-q-developer-cli/refs/heads/main/schemas/agent-v1.json",
  "name": "harness-{role}",
  "description": "One-line purpose",
  "prompt": "Full system prompt with identity, capabilities, modes, rules",
  "hooks": { "preToolCall": [{"command": "python3 hooks/outbound_gate.py"}] },
  "mcpServers": { "server-name": { "command": "...", "args": ["--include-tools", "tool1,tool2"] } },
  "resources": ["file:///path/to/context.md"]
}
```

### Required Sections in Agent Prompt

Every specialist agent prompt MUST include:

1. **Identity**: "You are harness-{role}, a specialized {purpose} agent for <owner role>."
2. **Brain Access**: Vault path, key directories, search strategy
3. **Common Prompts**: Reference to workflows/README.md routing table
4. **Specialized Prompts**: Agent-specific @acronym triggers
5. **Modes**: Named operational modes with step-by-step instructions
6. **Rules**: Agent-specific behavioral rules
7. **Subagent Delegation**: Full list of available agents with use cases
8. **Agent Roster**: Brief roster for handoff guidance

## Context Profiles

Defined in `config/agent-context-map.yaml`. Six profiles:

| Profile | Resources | Agents |
|---------|-----------|--------|
| developer | design-standards.md | zeus, prometheus, atlas, hermes, athena |
| communicator | org-context.md, comm-standards.md | calliope, iris, clio |
| researcher | org-context.md | hermes, argus |
| task_manager | org-context.md, task-radar.md | hephaestus |
| reviewer | org-context.md, design-standards.md | socrates, athena |
| domain_specialist | (per-agent) | proteus, apollo |

### Baseline (ALL agents)
- `.kiro/steering/core-rules.md`: coding rules, git practices, AWS standards
- `.kiro/agents/ROSTER.md`: who does what

### Sync
Run `python3 utils/sync_agent_context.py` to apply context map to all agent JSONs. Idempotent.

## MCP Tool Scoping

**Principle**: Each agent gets ONLY the tools it needs. Use `--include-tools` to whitelist.

| Agent Type | MCP Pattern |
|-----------|-------------|
| Orchestrator (zeus) | All servers, broad tool access |
| Writer/Comm | `<mail-calendar-mcp>` (draft), `<chat-mcp>` (post/search), `<docs-mcp>` (read/write) |
| Researcher | `<chat-mcp>` (search/history), `<docs-mcp>` (search), `<enterprise-search-mcp>` |
| Task Manager | `<tasks-mcp>` (full CRUD), `<mail-calendar-mcp>` (to-do) |
| Dev agents (agentcore, iac) | `<enterprise-search-mcp>` |
| Leaf agents (skeptic, designer) | No MCP: pure reasoning, uses resources only |

## Creating a New Agent

1. Create `.kiro/agents/{name}.json` using structure above
2. Assign context profile in `config/agent-context-map.yaml`
3. Add per-agent overrides if needed
4. Run `python3 utils/sync_agent_context.py` to apply resources
5. Run `python3 utils/generate_ecosystem.py` to update agent-roster.md
6. Run `python3 utils/audit_hooks_mcp.py` to verify hooks + MCP wiring
7. Add to workflows/README.md if agent has trigger acronyms
8. Test: `kiro-cli chat --agent harness-{name}` with a representative query

## Agent Consolidation Rules

- **Cap the roster** (for example 30 agents). Add an agent only for a genuinely distinct lens or
  domain with its own scored dimensions. Counts drift: verify with `ls .kiro/agents/*.json | wc -l`
  before trusting any number written in a note.
- **Merge when**: Two agents share >70% of their tools AND prompts
- **Split when**: An agent's prompt exceeds 5000 chars or has >3 distinct modes

## Hook Assignment

All agents get safety hooks. Assignment by type:

| Hook | Applies To | Purpose |
|------|-----------|---------|
| `hooks/outbound_gate.py` | ALL with chat/email MCPs | Block unapproved sends |
| `hooks/lib/scan.py` (via `.git/hooks/pre-commit`) | git pre-commit hook, not agent-wired (see note) | Block secrets and PII in commits |
| `hooks/observe.py` | all agents except the analyzer and the exec gate | Capture workflow observations |

Why: a wiring table can drift from the real configuration. Verify wiring claims with `grep -l "{hook-name}" .kiro/agents/*.json`, or run
the wiring verifier, before trusting a table like this one. The git pre-commit hook
(`.git/hooks/pre-commit`, which runs `hooks/lib/scan.py`) reads `git diff --cached`; it never appears in an agent JSON `hooks` block, so the
wiring verifier excludes it explicitly.

## Review Checklist (for athena agent reviews)

- [ ] Prompt has all 8 required sections
- [ ] MCP tools scoped (no unnecessary access)
- [ ] Context profile assigned in agent-context-map.yaml
- [ ] Hooks wired (safety hooks mandatory)
- [ ] Resources include baseline (rules.md, agent-roster.md)
- [ ] Delegation instructions present
- [ ] No hardcoded paths (use config resolution)
- [ ] Tested with representative query

## Orchestration Rules

### Workflow Agent Declaration (MANDATORY)
Every workflow MUST declare in its YAML frontmatter:
```yaml
agents:
  primary: {agent_name}
  pipeline: [{agent1}, {agent2}, ...]
```
Every skill MUST declare in its SKILL.md frontmatter:
```yaml
agent: {agent_name}
pipeline: "{agent1} → {agent2} → ..."
```

### Pipeline Execution Rules
1. **Sequential**: Each stage's output feeds into the next. A FAIL at any review stage blocks progression.
2. **Skip conditions**: See [[agent-orchestration]] for when to skip stages (internal-only, no factual claims, routine messages).
3. **Hand-back on FAIL**: If aletheia FAILS, the draft returns to the drafter (calliope/clio) for correction, then re-runs aletheia.
4. **Zeus assembles**: The orchestrator (zeus) runs the pipeline, collects outputs from each stage, and presents the final result to the user.

### Communication Pipeline (MANDATORY for outbound)
```
Prior-comm search → Drafter → aletheia (facts) → chiron (impact and strategy, if customer) → themis (exec, if leadership)
```
- **NEVER skip aletheia** for customer-facing content
- **NEVER skip themis** for leadership-audience content
- chiron is optional for internal/routine messages
- **Anti-slop lens**: for any prose/report/deck, aristarchus applies the anti-slop matrix
  ([[anti-slop-matrix]] / [[anti-slop-framework]]): S1 specificity · S2 point-of-view · S3 filler ·
  S4 structure-fit · S5 voice/cohesion (+ V1 visual-weight). Owned by aristarchus (respects the
  CAP-6 reviewer invariant), gated at the Crucible tiered threshold. Defers facts→aletheia, exec-fit→themis.
- For outbound prose, sappho, aristarchus and the slop_linter L0 gate are default members; a run omitting any must name the omitted lenses and is not the Polish Loop.

## Communication Quality: Authority Map (who owns what)

Communication quality is enforced in **layers**, each with ONE owner. This map exists so the
layers do not duplicate or contradict each other (prior overlap: the humanizer 25-pattern list
vs the anti-slop 6-class framework). 

| Layer | Owner | Mechanism | Severity | Scope |
|-------|-------|-----------|----------|-------|
| **L0 Residue** (machine artifacts: oaicite, turnNsearchN, utm_source=chatgpt.com) | `utils/slop_linter.py` | Deterministic grep, fence/quote-aware | **HARD BLOCK** (exit 2, manual run before send; no hook calls it) | Every outbound send (email/chat) |
| **L0 Placeholder** ([Your Name], INSERT_URL, 20XX, lorem ipsum) | `utils/slop_linter.py` | Deterministic grep | **SOFT WARN** (manual run before send) | Every outbound send |
| **L0 Date/day** (day-of-week vs date mismatch) | `utils/date_linter.py` | Deterministic extract-then-verify, 3-state | **HARD BLOCK** on confirmed mismatch; WARN on ambiguity (manual run; the `hooks/date_check.py` gate covers common formats at send) | Every outbound send |
| **L1 Slop prose** (specificity, point-of-view, filler, structure, voice) | aristarchus | `anti-slop-matrix` scored 1-5 | Advisory score, gated at Crucible threshold | Prose/report/deck review |
| **L1 Human voice** (AI tells, professionalism floor) | sappho | `humanizer` skill (26 patterns + §Z floor) | Rewrite, advisory | Prose rewrite |
| **Facts / citations** | aletheia | Claim verification | **VETO** (hard) | All factual claims |
| **Exec fit / buried lede** | themis | Exec-readiness score | Gate (≥ threshold) | Leadership-facing |
| **impact and strategy framing** | chiron | Mentor review | Advisory | Customer/leadership |
| **Plain-language style lint** (weasel words, passive voice, Latinisms) | a style linter + writing skill | Deterministic lint plus skill guidance | **WARN-only** | Narratives and drafts |
| **Legal guardrails** (your organization's rules) | [[legal-guardrails-register]] (rules you fill in) | Rules note applied by the drafter; optional warn-only lint | Advisory | All outbound content |

**Overlap and single owner per topic:** the style linter, `slop_linter` (L0) and the humanizer
(sappho) overlap on dashes and weasel words. One owner per topic: weasel words / unquantified
claims -> style linter (aristarchus scores); AI tells -> humanizer (sappho); machine residue / placeholders
-> `slop_linter`.

**Why layered:** deterministic L0 gates (residue, placeholder, date) run mechanically on the exact
outbound bytes and need no model judgment: they are cheap, high-precision, and never wrong about a
literal token. The L1 prose/voice layers need judgment and are therefore advisory + scored, never a
silent hard block. Facts are the one judgment layer with a hard veto (a false claim is never shippable).

### Deterministic-vs-scored split (why no banned-phrase hard-block)
A deterministic hard-block is justified ONLY where the signal is near-100%-precision: machine residue,
unresolved placeholders, a provably-wrong weekday. Banned-phrase/single-surface-tic detection
(em-dash density, rule-of-three, "delve") is a **weak signal per document** (a working assumption, not a
figure we measured; see the anti-slop framework note). So banned-phrase work stays at the **L1 scored layer**
(aristarchus/anti-slop-matrix), never a deterministic block: a mechanical block on a weak signal
would train the user to ignore the gate.

Before shipping a new lint rule, run it over a real past corpus, report flags per 1k words and the false-positive count, narrow it to the precision bar, and ship it warn-only behind a kill-switch env var.

## Communication Firewall Rule (markers advise, they never convict)

Applies to every L0 linter and L1 reviewer in the authority map above:

1. **A marker is a mechanical defect, not an authorship verdict.** `slop_linter` reports "this token
   should not be here," never "AI wrote this." No harness gate emits an authorship judgment.
2. **Markers never convict alone.** A single surface tic (one em-dash, one hedge) is never a block.
   L0 hard-blocks fire only on near-100%-precision signals (residue, placeholder, confirmed date
   mismatch). L1 scores clusters, not singletons.
3. **Severity ≠ confidence.** A BLOCK means "high-precision defect," not "high-confidence AI." The
   two are different axes; never conflate them in a message to the user.
4. **The fixer is never the scorer.** The agent that rewrites a draft (sappho/calliope) is never the
   same agent that re-scores it (aristarchus/themis). Self-review rubber-stamps its own repair
   (documented drift). This reinforces the steering **Critic Authority Rule**.
5. **Ambiguity warns, it does not block.** Where a deterministic linter cannot bind a signal
   confidently (e.g. an unpaired weekday + date), it emits WARN, never BLOCK: the false-positive guard.

### Design Pipeline
```
athena (design) → socrates (challenge) → [back to athena if NEEDS_CHANGES]
```

### Report Pipeline
```
clio (research + draft) → aletheia (verify claims) → themis (exec gate)
```

## Related

- [[agent-orchestration]]: Full pipeline matrix (which agents, which order, when to skip)
- [[prior-comm-search-protocol]]: Pre-draft communication search protocol
- [[review-teams]]

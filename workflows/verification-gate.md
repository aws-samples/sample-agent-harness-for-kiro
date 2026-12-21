---
agents:
  primary: daedalus
  pipeline:
  - daedalus
date: 2026-05-08
type: workflow
acronym: VG
aliases:
- VC
- verification gate
- verify complete
- completion process
- are we done
- is it done
- done check
- run the gates
- check the gates
- pre-flight
- pre-flight check
- what's left
- what's missing
- ready to ship
- ship check
tags:
- type/workflow
- status/active
pii: none
tier: quality
needs: []
description: 10-gate ladder from built to live; wired and integrated are gates, not hopes.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Verification Gate (VG)

Post-build completion checklist. Runs through a sequential ladder of gates to confirm work is truly done, not just coded but built, tested, wired, documented, committed, pushed, integrated, deployed, and verified live.

## Trigger
"VG", "VC", "verification gate", "verify complete", "completion process", "are we done", "is it done", "done check", "run the gates", "check the gates", "pre-flight", "what's left", "what's missing", "ready to ship", "ship check"

## Scope Detection

Auto-detect from context, or accept explicit override:
- `VG local`: gates 1-7 only (no deploy/live)
- `VG deploy`: full 10-gate ladder
- `VG` alone: auto-detect based on what was built

### Scope Rules
- If changes touch AWS resources, CloudFormation, CDK, Lambda, or deployment configs → **deploy** scope
- If changes touch only local files (workflows, steering, brain, scripts, prompts) → **local** scope
- If changes touch MCP servers, daemon config, or MCP host settings → **deploy** scope
- If ambiguous → ask

## The 10-Gate Ladder

| # | Gate | Question | Evidence Check |
|---|------|----------|----------------|
| 1 | **Built** | Does it compile/run without errors? | Run build/import, check for syntax errors, missing deps |
| 2 | **Tested** | Do unit/integration tests pass? | Run test suite, report pass/fail counts |
| 3 | **Validated** | Does it do what was asked? Acceptance criteria met? | Compare output against original requirement |
| 4 | **Wired** | Is it connected to the system? Imported, called, routed, registered? | Check imports, workflow routing, README entries, skill manifests |
| 5 | **Documented** | README/steering/brain updated? Docstrings present? | Check for stale docs, missing entries |
| 6 | **Committed** | Git committed with proper message format? | `git status`: no unstaged changes for this work |
| 7 | **Pushed** | Pushed to ALL remotes? | `git log --oneline -1` vs remote HEADs |
| 8 | **Integrated** | Works with existing system? No regressions? | Run broader test suite, check dependent components |
| 9 | **Deployed** | Live in target environment? | Check AWS resource status, daemon health, MCP host health |
| 10 | **Verified Live** | Confirmed working in production with real data? | End-to-end test with actual inputs, check logs/output |

## Steps

### 1. Determine Scope
- Check what was built in this session (git diff, recent files modified)
- Apply scope rules above
- Announce: "Running VG ({scope}): {N} gates"

### 2. Run Gates Sequentially
For each applicable gate:
1. State the gate name and question
2. Run the evidence check (use tools: git, test runners, grep, file reads)
3. Report: ✅ PASS (with evidence) or ❌ FAIL (with what's missing)
4. If FAIL: state exactly what action is needed to pass

### 3. Present Summary Table

```
| # | Gate | Status | Evidence / Blocker |
|---|------|--------|--------------------|
| 1 | Built | ✅ | No errors on import |
| 2 | Tested | ✅ | 12/12 tests pass |
| 3 | Validated | ✅ | Matches acceptance criteria |
| 4 | Wired | ❌ | Not in workflows/README.md |
| 5 | Documented | ❌ | Missing docstring on main function |
| ...| ... | ... | ... |
```

### 4. Action Items
- List all FAIL gates with specific fix actions
- **Fix automatically**: do not ask permission for gates 1-5 fixes (add README entry, create skill folder, add docstrings, etc.)
- **Gate 6 (Commit) and Gate 7 (Push): invoking VG IS explicit user approval to commit and push.** Do not re-ask. The user triggered VG knowing it completes the work. Commit only the files related to this work (selective staging per steering rules).
- After fixes, re-run failed gates to confirm

### 5. Final Verdict
- **ALL PASS**: "✅ VG complete. This work is done."
- **SOME FAIL**: "⚠️ {N} gates remaining. Fix and re-run `VG`."

## Gate Details & Evidence Checks

### Gate 1: Built
```bash
# Python: attempt import
python3 -c "import {module}"
# Or run the build command for the project
```

### Gate 2: Tested
Run tests through the **bounded-test-runs** skill (`.kiro/skills/bounded-test-runs/`):
per-test timeout, wall cap, background + poll for anything over ~2 min. Use the repo's bounded runner
(e.g. `scripts/run-tests.sh`) if it has one. Never a bare foreground full suite.
```bash
# Run project test suite
python3 -m pytest tests/ -q
# Or project-specific: python3 test_runner.py
```

### Gate 3: Validated
- Re-read the original requirement/task description
- Compare actual output/behavior against stated acceptance criteria
- If no formal criteria: ask "does this do what you asked for?"

### Gate 4: Wired
- For workflows: check `workflows/README.md` for entry
- For functions: `grep -r "function_name" .` to find callers
- For MCP tools: check registration in config
- For skills: check `.kiro/skills/` for SKILL.md
- For prompts: check `prompts/` and routing table

### Gate 5: Documented
- Check file has docstrings/comments
- Check README mentions new functionality
- Check steering/brain index if applicable
- Check YAML front matter present (for workflow/prompt files)

### Gate 5.5: Self-Contained (Goldfish): advisory, for plan/design/start-prompt docs
Applies ONLY when the work product includes a plan, design doc, or start-prompt a fresh
reader must act on. Confirms the doc passes the Goldfish test (actionable cold).
```bash
# Deterministic half (hard-fail on placeholders / missing refs):
python3 utils/goldfish_gate.py docs/<the-plan>.md
# Live comprehension half (agent-side: emits a prompt for a zero-context reader):
python3 utils/goldfish_gate.py docs/<the-plan>.md --prompt
#   then: use_subagent(agent_name="benchmark-bare", query=<that prompt>)
#   then score the reply: run_goldfish(doc, agent_reply=<reply>) -> 🟢/🟡/🔴
```
- **Hard-FAIL only** on the deterministic class (placeholders, missing refs): blocks like gate 5.
- **Advisory** on comprehension: 🟡 (soft gaps) / 🔴 (fresh reader couldn't reconstruct) are
  surfaced with the gaps, not auto-blocking: comprehensibility ≠ correctness.
- Loud-soft-fail: if the agent step can't run, report 🔴 "run agent-side", never a false green.
- Skip for code-only changes with no acting-cold doc.

### Gate 6: Committed
```bash
git status  # Should show clean working tree for this work
git log --oneline -1  # Verify commit message format
```

### Gate 7: Pushed
```bash
git remote -v  # List all remotes
# Verify each remote has the latest commit
git log --oneline -1 origin/main
git log --oneline -1  # Compare
```

### Gate 8: Integrated
- Run full test suite (not just new tests), once per MR, through bounded-test-runs (`--bg`, then poll)
- Say up front when the full suite will take more than a few minutes
- For any failing test, find the commit that introduced it (git log / git blame), then fix it or report it with that commit before passing the gate. If it is not found within the last ~20 commits, report it as unattributed rather than bisecting open-ended
- Check dependent workflows still function
- Verify no import errors in consuming modules

### Gate 9: Deployed
- For AWS: check resource exists and is active
- For daemon tasks: `curl -s http://<your-mcp-host:port>/health`
- For MCP servers: verify the server answers one real tool call
- For web reports: check S3/CloudFront or <internal-host>

### Gate 10: Verified Live
- Execute the feature end-to-end with real inputs
- Check logs for errors
- Confirm output matches expectations in production context

## Scope Profiles

### Local (gates 1-7)
Applies to: workflows, prompts, steering, brain updates, scripts, local tools

### Deploy (gates 1-10)
Applies to: AWS resources, MCP servers, daemon tasks, web deployments, infrastructure

### Quick (gates 1, 4, 6, 7)
For trivial changes: `VG quick`: just built, wired, committed, pushed.

---
date: 2026-04-02
type: runbook
tags:
  - type/runbook
  - scope/ops
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Runbook: agent debugging

## Trigger
An agent produces wrong output, fails silently, or does not use the expected tools.

## Diagnosis

### 1. Check the observations log
```bash
tail -20 logs/observations.jsonl | python3 -m json.tool --json-lines
```
Look for: tool errors, unexpected tool choices, missing tool calls.

### 2. Check the agent config
```bash
python3 -m json.tool .kiro/agents/<agent-name>.json
```
Verify: MCP servers listed, hooks attached, prompt correct.

### 3. Check hook execution
```bash
grep "<agent-name>" knowledgebases/hook-manifest.md
```
Verify that the expected hooks are wired. Check hook scripts for errors.

### 4. Check MCP availability
```bash
grep -E "OK|DOWN" knowledgebases/source-health.md
```

## Common issues

- **Agent does not use tools:** does the system prompt mention them? Is the MCP server loaded?
  Deferred tools must be loaded before they can be called.
- **Agent hallucinates data:** brain content may be stale. Run a brain sync, then verify against a
  live source.
- **Agent sends unauthorized messages:** check that the outbound-safety hook is wired and that the
  agent's tool permissions are scoped.
- **Agent is slow:** check context-window usage (tool schema overhead) in the brain health report.

## Regenerate the agent ecosystem
```bash
python3 utils/generate_ecosystem.py
python3 utils/wiring_verifier.py --list
```

## Related
- [[runbook-hook-troubleshooting]] · [[agent-design-standards]]

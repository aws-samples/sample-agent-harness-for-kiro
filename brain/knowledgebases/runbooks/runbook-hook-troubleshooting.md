---
date: 2026-04-02
modified: 2026-11-10
type: runbook
tags:
  - type/runbook
  - scope/ops
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Runbook: hook troubleshooting

## Trigger
A hook blocks a legitimate action, hangs, or fails silently.

## Diagnosis

### Check the hook manifest
```bash
cat knowledgebases/hook-manifest.md   # generated: hooks by event, script and agent
```

### Test a hook manually
Feed it the JSON payload on stdin, exactly as the runtime would:
```bash
echo '{"hook_event_name":"preToolUse","tool_name":"post_message","tool_input":{"text":"test"}}' \
  | bash scripts/<hook-name>.sh
echo "Exit code: $?"
```
- Exit 0 = pass
- Exit 2 = blocked (PreToolUse hooks); stderr is shown to the agent
- Kiro CLI 3.x payloads use `tool_name`, `tool_input` and `tool_response`. Older payloads used
  `toolName` / `output`; keep a fallback if you support both.
- Deferred MCP tools may arrive wrapped as `tool_call{tool_id, arguments}`: a gate must unwrap
  them or it sees no tool name.

### Common issues

- **Hook hangs:** read stdin once with plain `cat` and let the runtime's hook timeout bound it.
  Do not rely on GNU `timeout`; it is not on the default macOS PATH.
- **Hook blocks a legitimate action:** check the hook logic. The outbound-safety hook blocks
  send/reply/forward by design (draft-first).
- **Hook does not fire:** verify it is registered (agent JSON `hooks` block or a standalone hook
  file) and that its tool matcher matches the canonical tool name.
- **Advisory output vanishes:** some runtimes drop stdout of exit-0 PreToolUse/PostToolUse hooks.
  Relay advice at the next UserPromptSubmit instead.
- **Hook fails silently:** check whether `2>/dev/null` swallows errors. Add logging.
- **Stop hooks:** always exit 0; a non-zero Stop exit can mean "continue" to the runtime.

### Regenerate the manifest after changes
```bash
python3 utils/wiring_verifier.py --list
```

## Related
- [[runbook-agent-debugging]]

<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->
# Where the V3 agent and hook formats in this kit come from

Checked on 2026-11-10. Re-check on publish day and on each new kiro-cli minor version.

| # | Source | Used for |
|---|--------|----------|
| 1 | https://kiro.dev/docs/permissions/ | Capabilities (fs_read, fs_write, shell, web_fetch, web_search, mcp, subagent, ...), effects (deny/ask/allow/evaluate), `deny > ask > allow` across scopes, the `agent` scope = the `permissions` field in an agent profile, `match`/`exclude` glob syntax, sub-agent rule (stricter of parent and sub-agent wins) |
| 2 | https://kiro.dev/docs/cli/v3/permissions/ | 2.x `toolsSettings`/`allowedTools` replaced by `permissions.rules` with `capability`, `match`, `effect`; regex patterns rewritten as globs; sub-agent allow rules belong in the parent agent's `permissions.rules` |
| 3 | https://kiro.dev/docs/hooks/ | Standalone `.kiro/hooks/*.json` schema: `version: "v1"`, `hooks[]` with `name`, `description`, `trigger` (PascalCase), `matcher`, `action {type: command, command}`, `timeout`, `enabled` |
| 4 | https://kiro.dev/docs/cli/v3/hooks-migration/ | 2.x camelCase triggers map to V3 PascalCase (`agentSpawn` -> `SessionStart`, `userPromptSubmit` -> `UserPromptSubmit`, `preToolUse` -> `PreToolUse`, `postToolUse` -> `PostToolUse`, `stop` -> `Stop`) |
| 5 | https://github.com/aws-samples/sample-kiro-cli-multiagent-development (docs/hooks.md, docs/permissions.md, hooks/*.json) | Worked examples of V3 standalone hooks with `matcher` regexes on tool ids, "V3 hooks apply to all agents in the workspace, there is no per-agent hook scoping", "fs_read deny globs make grep/file search fail closed", zero-ask design for unattended runs. That repo's agents are markdown with frontmatter; this kit uses the JSON agent form with the same fields plus `permissions` |
| 6 | Live probe on kiro-cli 3.1.0 (see the blog notes, summarised in `hooks/README.md`) | Only exit 2 blocks a PreToolUse call; exit 1 does not. Stdin event = `{session_id, hook_event_name, cwd, tool_name, tool_input}` |

Not verified live in this kit: the exact behaviour of `subagent` match patterns (agent names are
used) and whether unknown top-level agent fields are rejected. The kit therefore keeps agent JSON
to the documented fields (`name`, `description`, `prompt`, `mcpServers`, `resources`,
`permissions`) and keeps its own metadata in `agents-index.json` outside `.kiro/agents/`.

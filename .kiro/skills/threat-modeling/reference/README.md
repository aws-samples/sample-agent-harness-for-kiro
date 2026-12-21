<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->
# threat-modeling phase guides (read from upstream)

The nine phase guides and the threat-modeler prompt belong to the awslabs threat-modeling MCP
server (Apache-2.0). This pack does not redistribute them. Read them at the commit the harness
pins for the server:

- Repository: https://github.com/awslabs/threat-modeling-mcp-server (Apache-2.0; keep its LICENSE and NOTICE if you copy files)
- Pinned commit: `13e7135ec86f5293f522a2202f6282d3e3e92500`
- Phase guides: `.kiro/skills/phase-<N>-<name>/SKILL.md` in that repository
- Prompt: `.kiro/prompts/threat-modeler.md`

`thm guide <N>` prints the link for a phase. If you copy the files here yourself
(`reference/upstream-phases/phase-<N>-*.md`, `reference/threat-modeler-prompt.md`), it prints the
local copy instead. See `THIRD_PARTY.md`.

<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->
# MCP placeholder map

Agents in `.kiro/agents/` name MCP servers by ROLE, never by product. Every server ships
`"disabled": true` with a placeholder command. The installer does not substitute placeholders:
you edit them by hand. In each agent JSON that uses a placeholder, replace the placeholder
command with the server you use and flip `disabled` to `false`. Find those files with, for
example, `grep -l '<chat-mcp>' .kiro/agents/*.json`. Keep this table as your record of which
product fills each role.

## Role placeholders (pick your own server)

| # | Placeholder server name | Command placeholder | Role | Public options (examples, verify and pin before use) | Used by |
|---|-------------------------|---------------------|------|-------------------------------------------------------|---------|
| 1 | chat | `<chat-mcp>` | team chat: read channels and threads, post (gated) | the chat vendor's official MCP server, or a community server | aletheia, apollo, calliope, channel-crew-agent, clio, hermes, iris, zeus |
| 2 | mail-calendar | `<mail-calendar-mcp>` | email, calendar, tasks/reminders | a Microsoft Graph or Google Workspace MCP server | apollo, calliope, clio, hephaestus, iris, zeus |
| 3 | docs-store | `<docs-store-mcp>` | team document library | a Microsoft Graph (SharePoint/OneDrive) or Google Drive MCP server | argus, calliope, hermes, zeus |
| 4 | enterprise-search | `<enterprise-search-mcp>` | internal wiki / enterprise search | your enterprise search MCP; public stand-in: web search + `awslabs.aws-documentation-mcp-server` | aletheia, argus, hermes, zeus |
| 5 | enterprise-qa | `<enterprise-qa-mcp>` | internal Q&A service (optional) | none required | argus |
| 6 | local-rag | `<local-rag-mcp>` | retrieval over the user's own files | any local RAG MCP, or the harness brain search | argus, clio, hermes, zeus |
| 7 | harness | `<harness-mcp>` | the harness's own MCP server (brain search, person resolver) | ships with the kit if enabled | apollo, clio, galileo, ptolemy, zeus |
| 8 | ticketing | `<ticketing-mcp>` | issues / tickets / task tracker | a GitHub Issues or Jira MCP server | hephaestus, iris, zeus |

Placeholders used only in prompts (not as servers): `<forge-api>` (GitHub/GitLab REST API used by
the MR reviewer and the channel crew agent), `<ai-security-review-mcp>` (optional extra
security review service), `<aws-creds-refresh>`
and `<sso-refresh>` (your credential refresh commands).

## Public servers (keep, pin a version, optional)

These are public and named directly. They ship disabled; enable the ones you want and replace
`<PINNED>` with an exact version (never `@latest`).

| # | Server name | Package | Used by |
|---|-------------|---------|---------|
| 1 | threat-modeling | awslabs threat-modeling MCP server (install: https://github.com/awslabs/threat-modeling-mcp-server) | daimon |
| 2 | threat-composer-ai | Threat Composer AI MCP server | daimon |
| 3 | ash | ASH (Automated Security Helper) MCP server (install: https://github.com/awslabs/automated-security-helper) | hoplite |
| 4 | chrome-devtools | `chrome-devtools-mcp` (attach to the user's browser; never kill it) | argus |
| 5 | aws-iac | `awslabs.aws-iac-mcp-server` | atlas, prometheus |
| 6 | aws-documentation | `awslabs.aws-documentation-mcp-server` | atlas |
| 7 | strands | `strands-agents-mcp-server` | prometheus |
| 8 | agentcore | `awslabs.amazon-bedrock-agentcore-mcp-server` | prometheus |

## User placeholders in prompts

Prompts use `{user.name}`, `{user.role}`, `{user.alias}` and `{user.chat_handle}`. They resolve
from `config/user.yaml`, which is not shipped: copy `config/user.yaml.example` to `config/user.yaml`
and replace the synthetic values. The installer keeps `config/user.yaml` out of git.

## Tool names in hooks

Hooks never hardcode a vendor's tool names. They read bare tool names from `gate-tools.json`;
the adapter (`hooks/lib/event.py`) strips server prefixes in every runtime form. Add your chat or
mail server's send tools to `send_tools` there.

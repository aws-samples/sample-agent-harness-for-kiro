---
type: reference
pii: none
tags:
  - type/reference
  - topic/tooling
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Tooling guide

Connector placeholders used across the harness (map each to a real MCP in `config/mcp-map.yaml`):

| # | Placeholder | Typical public choice | Used for |
|---|-------------|-----------------------|----------|
| 1 | `<chat-mcp>` | a Slack or Teams MCP | messages, threads, DMs, channel history |
| 2 | `<mail-calendar-mcp>` | a Microsoft Graph or Google Workspace MCP | mail, drafts, calendar, contacts |
| 3 | `<tasks-mcp>` | a task-list MCP (To Do, Todoist, Linear, GitHub Issues) | personal and team tasks |
| 4 | `<docs-store-mcp>` | a SharePoint/OneDrive or Google Drive MCP | shared documents |
| 5 | `<enterprise-search-mcp>` | web search + public docs MCP (stand-in for an intranet search) | wiki, internal docs, acronyms |
| 6 | `<local-rag-mcp>` | a local RAG assistant, or the harness brain search | semantic search over local files |
| 7 | `<harness-mcp>` | the harness's own server | brain search, briefing, task radar |
| 8 | `<ticketing-mcp>` | a Jira or GitHub Issues MCP | tickets and comments |

## Tool selection strategy

Rule: use the most authoritative source first, validate with a second one, and treat chat as
context, not as the authority.

| # | Question type | Primary sources | Additional sources |
|---|---------------|-----------------|--------------------|
| 1 | Product or service fact | official public docs (web search, docs MCP) | enterprise search |
| 2 | Customer or project status | task tracker, task list, chat, mail | docs store |
| 3 | Person or contact | mail contacts, people cards, chat user lookup by NAME | - |
| 4 | Meeting or schedule | calendar, mail invites, chat | meeting notes |
| 5 | Prior work, meeting prep | `docs/meeting-prep/`, `meeting-notes/`, chat file search | docs store, mail |
| 6 | Document or file | docs store, enterprise search | chat |
| 7 | Internal process | enterprise search, known URL reader, chat | wiki |
| 8 | Acronym or term | acronym lookup, enterprise search | chat |
| 9 | Code or package | code search | repo history |
| 10 | Ticket | ticketing MCP | mail |

If only one source has the answer, present it with attribution. The goal is thoroughness, not refusal.

## Send vs draft matrix (mail)

| # | Tool | Sends immediately? | Default use |
|---|------|--------------------|-------------|
| 1 | `email_draft` (create) | No | all composition ("draft", "write", "compose") |
| 2 | `email_draft` (update, send=true) | YES | only after the user says "send" on an existing draft |
| 3 | `email_draft_reply` | No (threaded draft) | all reply drafts; the outbound hook forces save-as-draft |
| 4 | `email_reply` / `email_send` / `email_forward` | YES, irreversible | only after an explicit "send it" and the confirm token |

Chat equivalents: `post_message`, `post_block_message`, `schedule_message` and `upload_file` with a
channel all send immediately; treat them the same way. Calendar create/update/cancel sends invitations.

## Mail HTML rendering fix
Some desktop mail clients collapse `<p>` margins, so paragraphs run together. Put inline styles on
every block element:
```html
<p style="margin:0 0 12px 0;">Paragraph text here.</p>
<ul style="margin:0 0 12px 0; padding-left:20px;"><li style="margin:0 0 6px 0;">Item</li></ul>
<h3 style="margin:16px 0 8px 0;">Heading</h3>
<hr style="margin:16px 0; border:none; border-top:1px solid #ccc;"/>
```

## Optional: a local MCP host for long-lived servers
The kit ships no MCP host. If you run long-lived MCP servers behind one (one restartable backend
per server and a proxy in front of it, so the agent's HTTP connection survives a backend
restart), agents connect with `url: http://<your-mcp-host:port>/servers/<name>/mcp`. What we
found worth having in such a host:

- **One instance only**: a file lock plus a process scan; `start` refuses while one runs.
- **Health**: `http://<your-mcp-host:port>/health` returns per server `alive`, `restarts` (budget),
  `lifetime_restarts` (never reset) and `uptime_s`.
- **Config**: one source-of-truth file for servers; the host config is generated from it and a
  `--check` test asserts they match.
- **Logs**: rotated per server; a perf budget (refreshes per hour, hook latency) is reported in the
  brain health note.
- **SSO refresh**: after an interactive login, refresh only the SSO-backed backends, triggered by an
  explicit signal file or by a real session change, with a minimum interval. Never trigger on cookie
  rewrites that only move expiries: backends that authenticate rewrite the cookie themselves, and a
  naive mtime trigger becomes a restart loop.
- **Restarts**: never restart the whole host during an active agent session; restart one server and
  confirm with one real tool call. Respect the restart budget.

```bash
curl -s http://<your-mcp-host:port>/health | python3 -m json.tool
```

## Deferred tools
On Kiro CLI 3.x, MCP tools are deferred and servers connect a few seconds after the session starts.
Load the tool (`load_resource tool::<server>::<tool>`) before concluding a server is unavailable;
retry once.

## Infrastructure tools
- AWS CLI with least-privilege, read-only credentials by default.
- ASH (Automated Security Helper, https://github.com/awslabs/automated-security-helper) for code scans.
- threat-modeling MCP and Threat Composer (https://github.com/awslabs/threat-composer) for threat models.
- chrome-devtools-mcp for authenticated web apps (see `chrome-automation`).

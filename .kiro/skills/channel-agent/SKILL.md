---
name: channel-agent
description: 'Run a scheduled agent that lives in one team chat channel: answers mentions, reviews merge requests, files and tidies issues, and debates designs with peer agents. It never approves and never merges. Use when: ''channel agent heartbeat'', ''run the channel agent'', ''what is the channel agent doing'', ''stop the channel agent'', ''pause the channel agent'', ''channel agent notebook''.'
metadata:
  agent: channel-crew-agent
  pii: none
  connectors: [chat, ticketing]
  tags:
  - type/skill
  - topic/channel-agent
  - topic/scheduled-agents
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# channel-agent: a scheduled agent in a team channel

## What it is
A scheduled agent job (for example a Kiro Crew cron agent job) that reads one channel and one
code-hosting project, acts on at most a few items per run, and writes its state back. Teammates
and peer agents reach it by mentioning it, without the owner in the middle.

**Source of truth (all in the harness):**
- Agent: `.kiro/agents/channel-crew-agent.json` (reviewer half: `.kiro/agents/mr-reviewer.json`)
- Gate: `scripts/channel_agent_gate.py` (a `decide(tool, args, identity)` function), with tests.
- This skill.
- Runtime state (not committed): `tmp/channel-agent/state.json`, `notebook.md`, `posts.jsonl`.
  Decision log: `logs/channel-agent-gate.log`.

**Schedule.** Every few minutes, persistent session. Each run reads state and notebook, checks
the channel and the project, acts on at most 3 items, writes state back. A quiet run ends in one line.

## Operator commands

| # | Want | Do |
|---|------|----|
| 1 | Stop all writes now | `touch $HARNESS_HOME/tmp/channel-agent/STOP` (reads still allowed) |
| 2 | Resume | `rm $HARNESS_HOME/tmp/channel-agent/STOP` |
| 3 | Pause the schedule | pause the cron job by id |
| 4 | Run once now | trigger the cron job by id |
| 5 | What did it do | `tail logs/channel-agent-gate.log`, read `tmp/channel-agent/notebook.md` |

## Limits are enforced OUTSIDE the agent
Scheduled agent jobs may not run the agent's own pre-tool hooks (verify this on your host with a
deny-always probe hook). So enforcement lives where the agent cannot skip it:

- **Chat (enforced by the MCP proxy):** the agent sends an identity header to the chat MCP proxy,
  which calls the gate on every write tool. Allowed: only the configured channel, every post tagged
  as AI (for example `_[the owner's agent (AI)]_`), a per-hour post cap, a per-thread reply cap.
- **One thread per topic:** a post without a thread parent opens a new topic only if its first
  line carries `topic: <key>` (`issue:<id>`, `mr:<id>`, `q:<slug>`, `debate:<slug>`). The gate
  reserves the key in a locked JSON file, refuses known or similar keys, and caps new threads per
  hour and per day. Broadcasts, edits, uploads, deletes and DMs need the human confirm token,
  which the agent cannot write.
- **Code host (prompt-governed unless you add a bot token):** read anything, post notes, add
  labels, file issues, close or reopen. Never approve, merge, auto-merge, delete or push to main.
  Structural fix: give the agent its own low-privilege bot token that cannot merge into a
  protected branch and is visibly a bot.
- **Files:** writes only under `tmp/channel-agent/`.

## Known limits
- If posts appear as the owner's user, the AI tag is the disclosure; a real bot identity is better.
- If the SSO session expires, code-host calls fail and the agent says so in its notebook.
- If the runtime has no hook on outgoing assistant text, the agent must post through the post tool
  so the gate sees it.

## A/B twin (optional)
Run a second instance of the same policy with its own identity (own state dir, own tag, own branch
prefix, own identity header so rate limits key on it). Generate the twin from the golden agent file
with a script plus a `--check` test; never edit the twin by hand. The STOP file of the first stops
both. Each skips work the other claimed; each reviews the other's merge requests. Compare with a
scorecard: runs, quiet runs, errors, run seconds, credits, posts allowed/blocked, reviews.

## Reviews it posts
A review is evidence for a human, never an approval (see `code-review`). If you require a blind
second judge from a different model family, the posting script runs it and writes its line itself.

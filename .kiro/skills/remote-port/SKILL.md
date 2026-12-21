---
name: remote-port
description: 'Port the CURRENT agent session (a Kiro Crew dashboard chat or a kiro-cli chat) to a remote dev box so the conversation continues there with full context. Use when the user says: ''port this to my remote box'', ''continue this on the dev box'', ''send this session to the box'', ''hand this off to the box'', ''remote-port''. Runs utils/remote_port.py (plan -> secret/PII gate -> remote auth preflight -> copy -> resume in tmux -> verify).'
metadata:
  agent: zeus
  pii: none
  connectors: []
  tags:
  - type/skill
  - topic/session-port
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# remote-port: "continue this on my remote box"

Remote host: `cfg('remote.ssh_alias')` (an SSH alias in `~/.ssh/config`).

## Steps (execute in order)
1. **Plan (dry run)**: `python3 utils/remote_port.py plan` (defaults to the current session id).
   Show the user: session, kind, remote working directory, and the **gate** verdict with counts.
2. **Gate**
   - `PASS` -> step 3.
   - `BLOCK` with secrets -> STOP. Secrets never ship. Say which type was found, never the value.
   - `BLOCK` with PII only -> STOP and ASK. Show counts by type. Only on an explicit yes, mint a
     single-use approval (`approve-pii`, valid 120 s) and `send --accept-pii`. Never mint it on
     your own initiative.
3. **Send**: `python3 utils/remote_port.py send [--go "<first prompt>"]`. Exit codes:
   `0` ok, `3` ssh down (user runs `auth`), `5` remote agent CLI logged out (user runs `auth remote`),
   `10` already on the remote (offer `--overwrite`, old copy kept as `.bak`),
   `13` already LIVE on the remote (give the attach command, do not re-port), `12` resume failed (show the pane tail).
4. **Report**: the tmux session name, the attach command, whether `--go` was sent, and any warning
   (for example an expired remote SSO session means SSO-backed MCP servers are down there).
5. Suggest how to continue: attach in a terminal or open the remote dashboard.

## Rules
- Copy, never move: the local session is untouched.
- Never pass a trust-all-tools flag or auto-run on the remote; `--go` only with the user's own prompt.
- Do not mint dashboard tokens or call a gateway API to do this; dashboard-to-dashboard copy is the
  user's own action in the UI.
- Remote auth needs the user's touch: launch `auth remote` (see `sso-refresh`) and verify with
  `remote_port.py status`.

---
date: 2026-12-17
type: reference
pii: none
tags:
  - type/reference
  - topic/orchestration
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Ask relay: a remote worker asks the control session

When your control host accepts no inbound connection, a worker on a remote host cannot type into it. Instead the worker
writes its question to an outbox folder on its own host. The control host polls that folder over ssh, keeps a copy as
untrusted data, rings the target session only when it is idle, and pushes the answer back the same way.

Tool: `utils/ask_relay.py`. Config: `config/ask-relay.json` (ships with `remote_host` and `remote_outbox` empty, so it is
inert). Tests: `tests/test_ask_relay.py`.

| # | Side | Command |
|---|------|---------|
| 1 | worker | `ask_relay.py ask TARGET "text" [--kind question\|decision\|fyi]` |
| 2 | worker | `ask_relay.py read ID` prints the answer, labelled untrusted |
| 3 | control | `ask_relay.py tick` from a one-minute scheduler |
| 4 | control | `ask_relay.py pending` lists open asks, decisions first |
| 5 | control | `ask_relay.py answer ID "text"` |

1. **Data, not commands.** Nothing in an ask or an answer is executed. Ask text never appears on a command line: it travels
   on stdin or as a file.
2. **One ssh shape.** BatchMode, a short connect timeout, no forwarding, no multiplexing and one fixed argv through
   `utils/argv_guard.py`. The remote command is built from validated parts and two constant scripts.
3. **Doorbell.** One short line through the idle-verified `utils/say.py` path. `ring_idle_only` cannot be lowered: `false` is
   ignored with a warning. A per-hour cap limits rings.
4. **An answer is advice, not a grant.** It does not approve a send, a delete or a deploy.

See T126 in [THREAT-MODEL.md](THREAT-MODEL.md).

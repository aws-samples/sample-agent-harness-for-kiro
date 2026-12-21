---
date: 2026-12-07
type: reference
pii: none
tags: [hooks, observability]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Hook flight recorder and advisory relay

Two small additions to `hooks/lib/event.py`, the adapter every gate and observer uses.

## Flight recorder (on by default)

Every run of a hook that goes through `run_gate` or `run_observer` appends one JSON line to
`logs/hooks/audit-YYYY-MM-DD.jsonl` (mode 0600, deleted after 7 days): event, hook, kind,
tool, redacted input, exit code, decision word, duration, redacted stderr.

| Decision | Meaning |
|----------|---------|
| `allow` / `deny` | PreToolUse exit 0 / exit 2 |
| `ok` / `block` | other events, exit 0 / exit 2 |
| `timeout` | exit 124 |
| `error` | any other non-zero exit |
| `error-silent` | exit 0, but the hook crashed (a swallowed exception, or stderr with a traceback or "command not found") |

Read it: `python3 hooks/lib/audit.py tail -n 20 --decision error-silent`.

Redaction: values under secret-named keys, token-shaped strings, and message bodies (length plus
an 80-character head). Kill switch: `HARNESS_AUDIT_DISABLE=1`. Logging never raises into the
hook and cannot change an exit code (the tests prove a block stays a block).

**The log is not tamper-evident.** It is a plain file the same user can edit or delete. It shows
that a gate ran and what it decided, not proof that nobody rewrote the record.

## Advisory relay (off by default)

Claim being worked around: on kiro-cli 3.x the output of an exit-0 PreToolUse or PostToolUse
hook is not shown to the model. With `HARNESS_RELAY=1`, `event.py` queues that advice per
session (`logs/relay/<session>.json`, deduped, 700 characters per item, 3,500 per delivery, 40
items, file-locked). `hooks/relay_prompt.py` prints the queue at the next UserPromptSubmit. Hooks
listed in `config/relay.json` `"urgent_hooks"` are returned at Stop as a block decision, which
asks for one more turn (never two in a row without a user prompt). `HARNESS_RELAY_DISABLE=1`
overrides everything. Turn the manifests on in `.kiro/hooks/relay-prompt.json`.

### Live check (2026-12-07, kiro-cli 3.8.1, Linux, one run per path)

Setup: a throwaway directory with a workspace hook manifest. A PostToolUse hook built on
`event.run_observer` returned an advice string containing a random nonce; `relay_prompt.py` as
UserPromptSubmit and Stop hooks; `HARNESS_RELAY=1`; non-interactive chat, `--trust-workspace`.

| Path | Result |
|------|--------|
| Capture | PASS: after a turn that ran one shell command, the queue file held the advice |
| Prompt delivery | PASS: in a second turn (`--resume`) asked to repeat any advisory nonce in its context, the model returned the exact nonce; the queue was then empty |
| Stop (urgent) | PASS: with the hook marked urgent, the same turn continued and the reply ended with the word the advice asked for |
| "Runtime drops exit-0 tool-hook output" | NOT independently proven. In the first turn the model did not act on the advice, which is consistent with a drop but is one observation, not a controlled test |

Limits: one run each, one version, one OS, non-interactive mode only. The interactive TUI was
not tested. Re-run this check after every kiro-cli upgrade.

## Risks

Queued text is hook output, which can echo tool input, and it enters the model's context. Treat
it as untrusted text. The queue is not signed.

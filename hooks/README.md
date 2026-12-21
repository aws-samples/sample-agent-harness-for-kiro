---
type: directory
purpose: Hook scripts for Kiro CLI 3.x: gates that can block a tool call and observers that record or advise
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, type/readme]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Hooks

30 hook scripts (32 manifests) for Kiro CLI 3.x. Each one is a standalone manifest in `.kiro/hooks/<name>.json`
(PascalCase trigger, `version: "v1"`) that runs a stdlib-only Python script in this folder:

```json
{"version": "v1", "hooks": [{"name": "outbound-gate", "trigger": "PreToolUse", "matcher": "*",
  "action": {"type": "command", "command": "python3 \"${HARNESS_HOME:-.}/hooks/outbound_gate.py\""},
  "timeout": 10, "enabled": true}]}
```

Kiro runs command actions in the project root. `HARNESS_HOME` points at the kit root when the kit
is installed elsewhere. On Kiro CLI 3.x hooks apply to EVERY agent in the workspace; there is no
per-agent scoping, so a hook that only matters for one kind of run checks an environment variable
(for example `HARNESS_SCHEDULED_AGENT`). `hooks-index.json` lists every hook with its trigger and
kind (gate or observer). Which hooks a profile turns on: `../profiles/*.json`.

## Why this exists

The scripts here run on Kiro hook events. Gates (PreToolUse) block a call with exit 2, and observers or advisories (PostToolUse, Stop, SessionStart, UserPromptSubmit) record, remind or learn. Shared code is in `hooks/lib/`.

## Event contract

Every script reads its event through `lib/event.py`.

| # | Field | Notes |
|---|-------|-------|
| 1 | `session_id` | string |
| 2 | `hook_event_name` | `PreToolUse`, `PostToolUse`, `UserPromptSubmit`, `SessionStart`, `PreCompact`, `PostCompact`, `Stop` |
| 3 | `cwd` | project root of the session |
| 4 | `tool_name` | Pre/PostToolUse only. The built-in shell tool is `execute_bash`, with `tool_input.command` |
| 5 | `tool_input` | object (a JSON string is parsed) |
| 6 | `tool_response` | PostToolUse only |
| 7 | `prompt` | UserPromptSubmit only |

Fields 1-5 were observed live on kiro-cli 3.1.0. Older 2.x names (`toolName`, `input`, `output`,
`tool_result`) are accepted as a fallback.

The adapter normalises tool names to the BARE name, so a gate matches `send_email` however the
runtime spells it:

| # | Form | Example | Bare name |
|---|------|---------|-----------|
| 1 | bare | `send_email` | `send_email` |
| 2 | `@server/tool` | `@mail/send_email` | `send_email` |
| 3 | `mcp_<server>_<tool>` | `mcp_mail_mcp_send_email` | `send_email` (longest match against names in `gate-tools.json`) |
| 4 | `tool_call` wrapper | `tool_call` + `tool_input: {tool_id: "tool::mail::send_email", arguments: {...}}` | `send_email`, and `tool_input` becomes the inner `arguments` |

Also handled: `server::tool` and `mcp__server__tool`. Forms 2 and 3 were seen in real hook logs;
form 4 is how deferred MCP tools were observed to arrive on 3.x. The wrapper branch stays even
where it was not probed live, because a gate that misses it sees no tool name at all.

## Exit codes: block with exit 2, and only exit 2

A live probe on kiro-cli 3.1.0 (one PreToolUse hook, headless run) showed:

| # | Hook exit | Result |
|---|-----------|--------|
| 1 | 1 | did **not** block: the command ran |
| 2 | 2 | blocked: "A PreToolUse hook blocked the command", with the hook's stderr |

The public docs say any non-zero exit blocks PreToolUse. The CLI we tested did not behave that
way, so this kit never relies on exit 1: every block is exit 2. Re-run
`tests/test_hooks_contract.py` and the probe after each kiro-cli upgrade.

Stop hooks always exit 0: V3 reads a non-zero Stop exit as "continue the turn".

## Fail closed vs fail open

| # | Kind | Runner | Malformed stdin | Exception inside the hook |
|---|------|--------|-----------------|---------------------------|
| 1 | Gate (blocks things) | `run_gate()` | exit 2 + message | exit 2 + message, traceback in `logs/hook-errors.log` |
| 2 | Observer (logs, advises, injects context) | `run_observer()` | exit 0 | exit 0, logged to `logs/hook-errors.log` |

A broken gate must never turn into a silent allow; a broken logger must never stop work. A
corrupted gate config (bad JSON) also fails closed. A MISSING `gate-tools.json`, or an empty
`send_tools` list, falls back to a built-in default list: the outbound gate is never empty.

Gates in this kit: `outbound_gate`, `date_check`, `chat_format_gate`, `scheduled_agent_gate`,
`commit_gate`, `egress_gate` (optional, off by default). Everything else is an observer.
`lib/approve.py` is a CLI for the user, not a hook.

## Advisory output on V3

Kiro CLI 3.x drops the output of exit-0 PreToolUse and PostToolUse hooks from the model's
context. So:

| # | Hook | What reaches the model on V3 | What the kit does |
|---|------|------------------------------|-------------------|
| 1 | instinct-check (PreToolUse) | nothing | still counts fires; the same rules are injected at SessionStart by `retro_spawn.py` |
| 2 | date-check WARN path | nothing (BLOCK path works) | ambiguous dates are only warned; put the "always give the year" rule in steering |
| 3 | tz-annotation (PostToolUse) | nothing | documented; put the UTC rule in steering |
| 4 | commit-gate "staged files" note | nothing on success | the block path (exit 2 + stderr) is what matters |
| 5 | UserPromptSubmit / SessionStart hooks | stdout is injected | `continuation`, `session_start_checklist`, `session_start`, `retro_spawn` print to stdout; `continuity` prints after a compaction and at session start (shadow by default) |

Advisories go to stderr with exit 0 only where they still help (a human watching the terminal,
or a runtime that relays hook output). Anything the model MUST see is either a block (exit 2,
stderr is shown) or injected at UserPromptSubmit/SessionStart.

### Flight recorder and advisory relay

`lib/event.py` writes one audit line per hook run (`logs/hooks/audit-*.jsonl`, 7 days, redacted;
read with `python3 hooks/lib/audit.py tail`). It is not tamper-evident. With `HARNESS_RELAY=1`
it also queues advice from exit-0 tool hooks, and `relay_prompt.py` delivers it at the next
prompt (urgent items at Stop). The relay is off by default. Details and the one live check on
kiro-cli 3.8.1: `../docs/HOOK-RELAY.md`.

## Draft-first: the confirm token

`outbound_gate.py` blocks send/post/book/delete tools until the user approved THIS send:

1. The agent shows the exact content and recipients and waits for an explicit "send it".
2. The gate blocks the call and records its hash (tool + full input) in
   `logs/outbound-blocked.jsonl` (recipients and subject only, no body text).
3. `python3 hooks/lib/approve.py --last` shows that call and writes a token bound to its hash
   (`${HARNESS_CONFIRM_TOKEN:-.harness/confirm.token}`).
4. The IDENTICAL call within `ttl_seconds` (120) passes and consumes the token. A changed
   recipient, subject or body is a different hash (`MISMATCH`); an old `date +%s` token is
   `UNBOUND`. Both block.
5. `HARNESS_HEADLESS=1` ignores the token, and `approve.py` refuses. Nothing detects a headless
   run for you and no launcher ships: `retro_stop.py` sets it for its own analyzer, and for
   anything else you set it in your cron or CI launcher (with `HARNESS_SCHEDULED_AGENT=<name>`
   when the scheduled-agent gate is on). Only then do unattended sends stay draft-only.

The agent can run `approve.py` (or write the file) itself, so the token stops accidental sends,
not a hostile model. See the README Security section for a hard boundary.

Tool lists live in `../gate-tools.json`: `send_tools`; `draft_tools` (exact names only);
`draft_flag_tools` (the only tools whose `draft`/`saveDraft` flag is honoured); `operation_tools`
(the only tools whose read `operation` is honoured); `send_shape_patterns` and
`mcp_outbound_words` (backstops so an unlisted send tool fails closed). Add your MCP server's
send tools to `send_tools`.

## Self-protection

`install.py --apply` records the sha256 of `hooks/**`, `gate-tools.json` and `config/*.json` in
`.harness/install.json`. The commit and outbound gates block (exit 2) a commit or a send when
any of those changed: "harness config modified since install; re-run install.py or review the
change". `HARNESS_ALLOW_LOCAL_EDITS=1` accepts your own edits. Code: `lib/integrity.py`.

## Optional egress gate

`egress_gate.py` (`.kiro/hooks/egress-gate.json`, `"enabled": false`) blocks shell commands that
send data (curl `-d`/`-F`/`-T`/`POST`/`@file`, wget `--post-*`, nc, ssh/scp/rsync, `gh api -f`,
python/node one-liners with urllib/requests/socket) to hosts not in
`../config/egress-gate.json` `allowed_hosts`. It parses commands best-effort
(`lib/shellparse.py`); a sandbox is the real control.

## Configuration and environment

| # | Variable | Default | Used by |
|---|----------|---------|---------|
| 1 | `HARNESS_HOME` | kit root | all |
| 2 | `HARNESS_CONFIG_DIR` | `HARNESS_HOME` | all (tests point it at a temp dir) |
| 3 | `HARNESS_LOG_DIR` | `$HARNESS_HOME/logs` (gitignore it) | all |
| 4 | `HARNESS_HOOK_PROFILE` | `standard` (`minimal` silences observers) | observers |
| 5 | `HARNESS_CONFIRM_TOKEN` | `.harness/confirm.token` | outbound gate |
| 6 | `HARNESS_HEADLESS` | unset | outbound gate |
| 7 | `HARNESS_SCHEDULED_AGENT` | unset | scheduled-agent gate |
| 8 | `HARNESS_RETRO_ANALYZE` | off | retro stop (learning analyzer) |
| 9 | `HARNESS_CRED_CHECK` | unset; its program must also be listed in `config/operator-programs.txt` (ships empty) | session start |
| 10 | `HARNESS_TZ` | machine zone | tz annotation |
| 11 | `HARNESS_HOOK_TEST_CRASH` | unset | tests only: forces a crash inside the hook body |
| 12 | `HARNESS_ALLOW_LOCAL_EDITS` | unset | commit + outbound gates: accept edited gate code/config |

Config files: `../config/scheduled-agent.json`, `chat-format.json`, `chat-tools.json`,
`instinct-categories.json`, `commit-gate.json`, `session-start.json`, `egress-gate.json`.

The git pre-commit hook `git/pre-commit` runs the same scanner as `commit_gate.py`
(`lib/scan.py`). `install.py --apply` COPIES it to `.git/hooks/pre-commit` and records its
sha256 (a symlink to a tracked file would let any commit rewrite the hook). It uses
`$HARNESS_HOME/hooks/lib/scan.py` only when `HARNESS_HOME` is inside the repo, and ignores
`HARNESS_CONFIG_DIR`. Git blocks on any non-zero exit, so it exits 1.

## Adding a hook

1. Write `hooks/<name>.py`:
   ```python
   import sys
   from pathlib import Path
   sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
   import event as ev

   def decide(e: ev.Event):
       if e.tool != "the_tool_you_gate":
           return None                      # allow
       if something_wrong(e.tool_input):
           raise ev.Blocked("why, and what to do instead")   # exit 2
       return None

   if __name__ == "__main__":
       ev.run_gate("my-gate", decide, ev.known_tool_names())  # or ev.run_observer(...)
   ```
   Use `run_gate` only if the hook blocks things; everything else uses `run_observer`.
2. Add `.kiro/hooks/<name>.json` with a PascalCase trigger and `"enabled": false`; turn it on
   through a profile.
3. Add the script to `GATES` or `OBSERVERS` in `tests/test_hooks_contract.py`. For a gate, add a
   `CASES` entry with one blocking event and at least one draft/read event. The parametrized
   tests then prove all four name forms, malformed input and an injected crash.
4. Run `timeout 300 python3 -m pytest -q tests/`.
5. If the model must see the hook's message, either block (exit 2) or move it to
   UserPromptSubmit/SessionStart; exit-0 Pre/PostToolUse output is dropped on V3.

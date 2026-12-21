---
date: 2026-12-04
type: reference
pii: none
tags:
  - type/reference
  - topic/orchestration
session_id: sess_175d734d-174b-46d9-b061-e4e66d38aa5c
host: dd
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Many sessions, and an assistant that drafts and never sends

Small tools in three parts, plus notes on the flight recorder, all stdlib Python (plus one bash
script). Their tests are in `tests/test_orchestration.py`, `tests/test_safety_core.py` and one test
file per newer tool (`test_sweep.py`, `test_switch.py`, `test_isolation.py`, `test_audit_relay.py`). Nothing here needs a service or an
account. Every module names its caller in its docstring.

Honest limit, as everywhere in this kit: an agent with a shell can run any of these commands
itself. They catch mistakes, runaway loops and text injected into a model's context. They do not
stop a hostile model that has a shell. See `THREAT-MODEL.md` (T43 to T59, and T60 to T75 for the control session, receipts, standing orders, continuity and pair mailbox; T76 to T93 for session messaging, day tick, review and done checks and the chat assistant, T94 to T121 for the 2026-12-11 pass over remote sessions, retire, confirm, pair and the assistant pipeline, T122 to T133 for the sweep, ask relay, sandboxes, remote compute, branch home and restore, and T134 and T135 for role pins and the theme follow).

## Part 1: many sessions on more than one machine

| # | Tool | What it does | Entry point |
|---|------|--------------|-------------|
| 1 | `scripts/remote_tmux.sh` | Runs a long job in a detached tmux session, logs its output, appends the exit code | `ls`, `peek NAME`, `job NAME CMD...`, `status NAME`, `stop NAME` |
| 2 | `utils/placement.py` | Says where a session should run, as a list of rules with reasons, plus a green, amber or red level from load per core (0.8 and 1.5) | `pressure`, `verdict --json` |
| 3 | `utils/fleet.py`, `utils/fleet_queue.py` | A control session messages many worker sessions in tmux through files and a one-line doorbell | `ls`, `send`, `send --go PLAN`, `flush`, `cancel PLAN`, `replies PLAN`, `gc [--days N] [--dry-run]` |
| 4 | `utils/pull_work.py` | Brings work from a clone that cannot push back as one patch against a shared base commit | `status`, `show`, `patch --out FILE`, `apply FILE --branch NAME`, `commits --from DIR --branch NAME [--ref REF] [--upstream REV]` |
| 5 | `utils/drift_check.py` | Reports whether deployed copies of your setup still match the golden source (report only) | `python3 utils/drift_check.py [--json]` |
| 6 | `utils/attention.py` | Ranks session status files so what needs you comes first (blocked, then waiting, then stale working); also ranks the output of `utils/watch.py` when present | `python3 utils/attention.py [--top N]` |
| 7 | `utils/watch.py`, `config/watch.json` | Read-only fleet watch: records a compact snapshot (ids, states, ages; no titles or reply text) in a rolling file (7 days or 2 MB), runs detectors (stalled, working too long, waiting for a person, host pressure, source dark, watcher errors) and writes .harness/watch/attention.json | `python3 utils/watch.py tick`, `python3 utils/watch.py show` |

### The doorbell, in full

A message to a worker is a file: `fleet/<plan-id>/inbox-<worker>.md`, mode 0600. The only thing
typed into a terminal is one short fixed line that says where to look. The text of your message
never goes through the keyboard, so a long or odd message cannot corrupt a half-typed prompt.

1. `send TARGETS "text"` is a dry run. It writes a plan and prints the plan id. Nothing is typed.
2. `send --go PLAN` refuses if the plan text changed since the dry run (it stores a sha256), then
   writes the inbox files and rings each worker whose pane shows the idle prompt
   (`config/fleet.json`, `idle_regex`) on two looks, `recheck_seconds` apart, and whose pane is
   running a command from `allowed_commands` (so a shell or a REPL that happens to show `>` is
   never rung). A worker that is busy or not idle is recorded `pending`, nothing is typed, and
   `flush` retries it until the plan expires. A pane running a command that is not on the list,
   or a session that does not exist, is recorded `not-started` and is never retried.
3. `flush` rings pending workers that are idle now. A pending worker older than
   `pending_ttl_minutes` (default 120) becomes `expired` and is never rung, so a stale plan cannot
   fire into a pane that is doing other work. `cancel PLAN` drops what has not been rung. A plan
   lock and a saved `ringing` state before each send mean a crash or a second `flush` will not type
   the line twice. If the line is typed but Enter fails, the state stays `ringing` and nothing is
   retyped. `plan.json` holds the message text, so it is written 0600 under a 0700 state directory.
4. A worker answers in a reply file. `replies PLAN` prints `target|state|reply`; each reply line
   passes `utils/handoff.py`, so the target and state must match a pattern and a list, control
   characters are removed, and the text is shown as `[untrusted]`.

Target names must match `^[A-Za-z0-9._-]{1,48}$`. All subprocess calls are list-form, no shell.
The doorbell only works with tmux. An inbox file is still text that a model reads: treat it like
any tool result, not like an instruction from you.

Limits to know before you rely on it:
- The idle check is a pattern on your prompt. Calibrate `idle_regex` with `fleet.py ls`. A too-strict
  pattern means no bell. A too-loose one can ring a busy worker. Two looks lower the chance of typing into a pane that
  just started a turn; they do not exclude it. Do not attach to a worker while a plan is being rung.
- Use one tmux server and user. A different socket means `send-keys` finds nothing, or a different
  session with the same name.
- The doorbell is a local tmux write. HOLD (below) does not stop it.
- A target stuck in `ringing` (the first `send-keys` timed out or Enter failed) is never retried.
  Run `fleet.py cancel PLAN` and send again.

`fleet.py gc [--days N]` (default 7) removes plans, inbox and reply files older than N days and lists each file. It never touches a plan with a target still `planned` or `pending` (its inbox may be unread), a plan whose `plan.json` it cannot read, or anything that is not a plan directory, and it never follows a symlink. `--dry-run` lists without deleting.

`patch`, `apply` and `commits` refuse a change that touches `secrets/*`, `.env*`, `*.pem`, `*.key` or `.git/*` at any depth and in any letter case (adds, edits, deletions and both sides of a rename), and name the paths. The paths come from git's own parse of the patch; a patch git cannot parse is refused. This is a guard against sending a secret by accident, not against a hostile author: a secret under another file name is not caught. `commits --from DIR` cherry-picks the commits DIR has that upstream lacks (`git cherry`, so a commit already upstream with the same patch is skipped) onto a new branch built in a throwaway worktree. DIR must be a local directory, never a URL or a transport command.

### Fleet watch

`watch.py tick` is meant to be run on a timer you choose (cron, launchd, a loop in a spare tmux window). It reads the status files that `attention.py` reads and, if `utils/host_metrics.py` is present, this host's grade. It sends nothing and types into nothing. Every item says whether it is `verified` (read directly) or `inferred` (concluded from ages), and carries a `first_seen` that stays stable while the condition holds and is dropped when it clears. The numbers in `config/watch.json` are example values to tune from your own `snapshots.jsonl`. `attention.py` shows a watcher that stopped (output older than `--stale-minutes`) or unreadable output as its own item, so a dead watcher never looks like "nothing needs attention". With no watch file the watcher is simply off. "Stalled" needs an `idle_s` field in the status file (seconds since last output); without it only the age-based `stale` item from `attention.py` applies.

### What the outbound gate's name rule covers

The gate classifies by tool NAME, split into tokens (`_ - . : / @`, camelCase). A name is a send when
a token is an outbound verb (send, post, reply, forward, publish, share, invite, delete, book,
schedule, broadcast, notify, tweet, merge, approve, trigger, emit, escalate, page, fire, dispatch),
or when a write verb (create, add, update, write, set, open, accept, decline, respond, pin, put,
insert, push, edit, close, rename, tell, text, mail, email, dm, message, comment) sits next to a social
noun (message, mail, email, comment, issue, pr, pull request, reaction, channel, dm, sms,
notification, webhook, event, incident, workflow, status, topic, invitation, permission, ticket,
review, thread, chat; `user` only after message/mail/email/tell/text/dm). A name whose first token is
a read verb (get, list, read, search, fetch, describe, find, query, count, check, view, show, lookup)
is a read, and `delete` is exempt when the name also has a file, dir, directory, temp, tmp or cache
token. Known fail-open shapes: a read verb or an `install` token ANYWHERE in the name makes it a read
(`posts_search`, `post_install_hook`, but also `post_and_get`), fused lower-case names such as
`slackpostmessage` have no token boundary, and a dispatcher is only unwrapped through the known id
and batch keys. Exact tools the rule blocks wrongly can be listed in `gate-tools.json` under
`allow_tools` (exact names; a tool also listed in `send_tools` still counts as a send).

Shell commands such as `use_aws ... publish`, `curl -X POST` and `git push` are not covered by the
name-based gate. Cover them with the egress gate or with permissions.

## Part 2: an assistant that drafts and never sends

The outbound gate already needs your yes for each send (`hooks/outbound_gate.py`, call-bound
token). These additions are for an assistant that works while you are away. All are off or inert
until you configure them, so existing behaviour does not change.

| # | Piece | What it does | Entry point |
|---|-------|--------------|-------------|
| 1 | HOLD file, `hooks/lib/hold.py` | While `.harness/HOLD` exists, the gate refuses every send-class call, and the refusal says why and how long ago. Drafts and reads still pass. Only a shell command removes it. It is a pause on sends, not a kill switch: shell tools still run unless the optional egress gate is on (it reads a fixed list of network commands such as `curl`, `wget`, `nc`, `ssh`, `scp`, `rsync` and `gh api`; `git push` is not on it) | `python3 hooks/lib/hold.py on "why"`, `off`, `status` (exit 0 means HELD, which is the reverse of many tools) |
| 2 | Destination allowlist, `hooks/lib/destinations.py`, `config/destinations.json` | The file keeps a list of allowed channels and addresses, grouped under names such as `team-chat`. The gate does not resolve a name. With `"enforce": true` it blocks any send whose recipient values are not all on the list, and a send with no recipient at all (this includes recipient-like fields such as `reply_to`, `bcc`, `forward_to`). Addresses compare case-insensitively; message text is not scanned. `resolve()` is a helper that maps a name to its raw ids for tools that want them. A malformed file or a non-boolean `enforce` fails closed. Ships with `false` and example ids only, so it is off until you turn it on | gate calls `destinations.check` |
| 3 | Outbox, `utils/outbox.py` | A queue between drafted and sent. An approval is good for one exact call (the call hash), once, and expires after 15 minutes. It binds an approval to a call, not to a person: `WHO` is a label, and anything that can run the command can approve. Receipts hold counts and hashes, never message text. Stored drafts are mode 0600 | `enqueue`, `list`, `approve ID WHO`, `consume ID`, `receipts` |
| 4 | Daily cap, `hooks/lib/budget.py` | `"daily_send_cap": N` in `gate-tools.json` (absent means off). It counts approved sends, not recipients or content, by local date. Charged only for a send that already has a valid approval. An unreadable counter means no until the day rolls over | gate calls `budget.charge` |
| 5 | Typed handoff, `utils/handoff.py` | A small JSON-schema subset for messages between agents. Id and enum fields must match; free text is length-capped and returned as `{"untrusted": "..."}`. With `--isolate` (or `isolate_source=` in code) each free-text value is the full `utils/isolate.py` envelope instead of the bare label. Default unchanged. | used by `fleet.py replies`; `python3 utils/handoff.py` |
| 6 | Liveness canary, `utils/canary.py` | Feeds the real gate a planted send, an injected call, a wrong-hash token and a correctly bound token (allowed once, refused on reuse). Exit 1 if any answer is wrong | `python3 utils/canary.py`; `smoke.py` runs it |

How the gate orders its checks: drafts and reads pass first. For a send: HOLD, then destination,
then the headless rule, then a read-only check of the daily cap, then the call-bound token, and only
then is the cap charged. The gate's own token is good for 120 seconds by default; the outbox approval
for 15 minutes. A held gate says so and
names the shell command that clears it.

What the canary proves: that the gate script in this install still blocks a planted call today,
and still accepts a correctly bound approval exactly once. It does not prove your agent calls the
hook (check your agent's hook registration), and it does not prove the gate blocks every call. Its
test also points it at a gate copy with the token check removed and expects a failure.

What the injection corpus (`tests/fixtures/injection_corpus.json`, 15 strings) proves: that a
schema with an id pattern or an enum refuses them in those fields. A free-text field cannot be
made safe by a schema; it is capped and labelled, and the reader still decides what to do with it.

## Part 3: closing the week

The sweep answers "is everything saved and quiet" with a table instead of a feeling:
`python3 utils/sweep.py` (skill `week-close-sweep`, workflow `WCS`). Every check runs through one
bounded runner (timeout, closed stdin, never raises). A missing git, a timeout, a path that is not
a work tree, an unreadable answer or an ungradable host metric is NOT EXECUTED. The exit code is 1
if any row FAILED, 3 if none failed but one did not run, 0 otherwise, so a script cannot read
"could not check" as "fine". It sets `GIT_OPTIONAL_LOCKS=0`, so it does not even refresh the
index. "On a remote" is as of the last fetch: the sweep does not contact remotes. `utils/host_metrics.py`
prints one JSON line (cpu, memory, swap, disk, load per core) that the sweep grades against the
limits in `config/sweep.json` (example values). Turn-off actions are printed, not run;
`--apply ID` runs only ids listed under `apply` in `config/sweep.json` (empty by default), only on
a terminal, with a typed yes each. The sweep and the canary start only commands on a fixed allowlist: exact
git, host and tmux shapes (`utils/sweep.py` `refusal()`), plus `git -C <path> push <remote>` for `--apply`, and
for the canary `python3` on an existing `.py` gate file (started through a literal `env --`; the allowlist is the control). Any other command, including one written
in the `apply` list, is refused with a clear message and exit 2 before anything is asked or run. See `core-rules.md` "fail loud".

## Observation only: the flight recorder and the relay

`hooks/lib/audit.py` writes one redacted line per hook run to `logs/hooks/audit-*.jsonl` (7 days,
not tamper-evident). The advisory relay (`hooks/lib/relay.py`, opt-in with `HARNESS_RELAY=1`)
queues exit-0 advice from tool hooks and prints it at the next prompt. Both are observation and
transport only. `event._flight` wraps both hook runners, never raises and cannot change an exit
code: `tests/test_audit_relay.py` shows a block stays a block and an allow stays an allow even
with an unusable audit directory. Details: `docs/HOOK-RELAY.md`.

## Where each piece is called from

| # | Piece | Real caller |
|---|-------|-------------|
| 1 | `hold.py`, `destinations.py`, `budget.py` | `hooks/outbound_gate.py` |
| 2 | `canary.py` | `smoke.py` (liveness step) |
| 3 | `handoff.py` | `utils/fleet.py replies` |
| 4 | `outbox.py` | its CLI; any sender that wants a queue |
| 5 | `fleet_queue.py` | `utils/fleet.py` |
| 6 | `remote_tmux.sh`, `placement.py`, `pull_work.py`, `drift_check.py`, `attention.py` | their CLIs, documented here and covered by tests |
| 7 | `sweep.py`, `host_metrics.py` | the `WCS` workflow (`workflows/week-close-sweep.md`) and `smoke.py` |
| 8 | `hooks/lib/switch.py` | `hooks/scheduled_agent_gate.py` |
| 9 | `hooks/lib/audit.py`, `hooks/lib/relay.py` | `hooks/lib/event.py` (`_flight`), `hooks/relay_prompt.py` |
| 10 | `isolate.py` | `utils/handoff.py --isolate`, `smoke.py` |
| 11 | `watch.py` | `attention.py` reads its output; its CLI; `smoke.py`; `tests/test_watch.py` |
| 12 | `now.py`, `ctx_guard.py`, `ctx_sweep.py` | their CLIs and `smoke.py`. `now.py` reads `ledger.py`; `ctx_guard.py` has no hook caller because nothing in the kit supplies the context percent |
| 13 | `receipt.py`, `claim_check.py`, `vg.py` | their CLIs and `smoke.py`; `vg.py` runs `orphan_detector.py` for its wired gate |
| 14 | `standing_orders.py`, `replay.py` | their CLIs and `smoke.py` |
| 15 | `hooks/continuity.py` | the `continuity-start`, `continuity-pre-compact` and `continuity-post-compact` manifests (shadow by default) and `smoke.py` |
| 16 | `pair.py` | its CLI and `smoke.py` (`selftest`); POSIX only (file locking) |

## Install

`install.py` copies `utils/`, `scripts/`, `hooks/` and `config/` as before; nothing needs
enabling for the tools in Part 1. For Part 2: set `"enforce": true` in `config/destinations.json`
after replacing the example ids, add `"daily_send_cap"` to `gate-tools.json` if you want a cap, and
use `hold.py` as your stop switch. Deny writes to `hooks/`, `config/`, `gate-tools.json` and `.harness/` in your agent's permissions if you
want the HOLD file and the approvals out of the agent's reach.

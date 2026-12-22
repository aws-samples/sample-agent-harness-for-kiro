---
date: 2026-12-18
type: reference
pii: none
tags:
  - type/reference
  - project/agent-harness
  - scope/kit-docs
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Harness details

Reference material for the sample agent harness for Kiro (MIT-0 sample code). It is the companion to the blog post "Only the Lessons a Machine Could Check Climbed Into Code". Statements about timings, costs and what ran describe my own setup and my own measurements, not guarantees about the kit.

## Why this exists

The post tells the story and keeps to what a reader needs to decide whether to try the kit. This doc holds the rest: the tested versions, the full command lists, the fleet and assistant details, and the limits of each tool. Where the post says "in the companion doc", it means this file.

## Contents

- [Why this exists](#why-this-exists)
- [Commands to try after install](#commands-to-try-after-install)
- [Timings, size and limits](#timings-size-and-limits)
- [Install, uninstall and tested versions](#install-uninstall-and-tested-versions)
- [Learning loop and cost](#learning-loop-and-cost)
- [OpenCode and LiteLLM](#opencode-and-litellm)
- [The fleet tools](#the-fleet-tools)
- [The hook file and the skill header](#the-hook-file-and-the-skill-header)
- [More kit tools](#more-kit-tools)
- [Git hygiene and the lesson tally](#git-hygiene-and-the-lesson-tally)
- [The assistant gates](#the-assistant-gates)

## Commands to try after install

Once it is installed, these run as they are: `python3 utils/now.py write` builds the control-session summary, `python3 utils/ledger.py needs` lists what waits on you, `python3 utils/controls.py status` shows the factory, assistant and everything switches and the send hold, and `python3 utils/day_tick.py status` shows the day-tick clock. Each prints something useful on an empty project. The sections below say what the others do.

The fleet and assistant parts land in your project's `utils/`, `hooks/lib/` and `scripts/remote_tmux.sh`, and the kit's `docs/ORCHESTRATION.md` walks through them. To try the doorbell, run your agent sessions in tmux, then `python3 utils/fleet.py ls`, `python3 utils/fleet.py send all "hello"` (a dry run that prints a plan id) and `python3 utils/fleet.py send --go <plan-id>`. The week-close sweep is `python3 utils/sweep.py`, and `python3 utils/session_sweep.py run` prints the session sweep as a dry run.


## Timings, size and limits

Timings: on my Mac laptop, three timed runs per profile in a fresh temporary repo took 0.3 s to install and 6.9 to 8.0 s for the smoke test (the smoke test now runs 104 checks on coder and 107 on assistant; the timings were taken at 102 and 105), with the clone excluded. Timings will vary with load.

The gates stop mistakes, not a hostile model. For a hard boundary, run the agent sandboxed or without a shell (README, Security). I recorded and sorted the 27 lessons myself from my steering file and commit history.

My own steering folder is about 300 KB of markdown on disk. I haven't measured how much a session loads, and the folder includes synced copies of some files, so it is probably less. The kit installs four steering files that come to about 32 KB (32,698 bytes), so it starts much lighter.

## Install, uninstall and tested versions

`docs/INVENTORY.md` lists every kit file with a one-line purpose, and a test fails when it goes out of date. The installer never overwrites a file you changed. The kit's copy lands next to it as `*.kit-new`. `install.py --uninstall --target . --apply` takes the kit out, but files you edited, their `*.kit-new` copies and hook logs stay. `smoke.py` exercises every enabled Kiro hook, and `--live` adds one headless (unattended) Kiro run.

The Kiro hooks need Kiro CLI 3.x. I tested with Kiro CLI 3.1.0, 3.2.1 and 3.8.1 (not the Kiro IDE), plus 3.9.0 for the compaction events only. On 3.8.1, `smoke.py --live` runs one headless Kiro run with a throwaway probe hook and confirms that a PreToolUse hook exiting 2 blocks the call. It doesn't run the kit's own gates under Kiro. I checked the advisory relay on Kiro CLI 3.8.1, Linux, non-interactive, one run each. The advice was captured, it reached the model at the next prompt, and a Stop-time continuation worked. I didn't test the interactive interface. Launch unattended runs with `kiro-cli chat --agent-engine v3`, because headless runs can otherwise fall back to an older 2.x engine, which loads no hooks.

Advisory relay: on Kiro CLI 3.x, advice from a hook that lets a call through may not reach the model. I haven't proven that in general. The kit's relay (`HARNESS_RELAY=1`, off by default) queues such advice and prints it at the next prompt. Turn it on if a hook's advice never reaches your agent.

The OpenCode adapter needs LiteLLM pointed at models on Amazon Bedrock, the only setup I tested. I tested OpenCode 1.19.6 and 2.4.3 with LiteLLM 1.111.1 (14 checks, December 1). On December 17 I re-ran four checks on OpenCode 1.19.6 only, with LiteLLM 1.114.0, the version the kit now pins.

## Learning loop and cost

The learning loop, Kiro Crew jobs and the remote setup stay off until you turn them on. The top 25 is the kit's default, `HARNESS_INSTINCT_TOP_K` in `hooks/retro_spawn.py`. The optional learning loop starts its own headless run (no interactive terminal) only if you switch on the `retro-stop` hook and set `HARNESS_RETRO_ANALYZE=1`.

On cost: the reviewer uses your agent's own model, so there's no extra API key. It cost about 2.2 credits per call in the turn I metered (it included edits; my own measurement, one account), so a four-reviewer round is about 9 credits. Multiply by the current [add-on credit price](https://kiro.dev/docs/billing/add-on-credits/) for dollars. A heavy build week, which also included other work, peaked at about 19,000 credits in interactive sessions in this repo, not counting scheduled jobs (my own measurement, one account).

## OpenCode and LiteLLM

The same gates also ran in OpenCode 1.19.6 and 2.4.3. After the install in the post, run `python3 ../sample-agent-harness-for-kiro/adapters/opencode/install_opencode.py --target . --apply`, and add `--models frugal` for the lower-priced profile. `adapters/opencode/check_opencode.py` is the script behind the 14 OpenCode checks.

The kit's hook audit log (one redacted line per hook run in `logs/hooks/`) should have exposed the skipped plugin, because a gate that never runs leaves no line. I haven't replayed the failure with the log on, so that is inference from the design. The log is a plain file, so its lines can be edited without a trace. It records a hook only if the hook runs through the kit's runner, so don't count on it for a hook written from scratch.

Lower-priced profiles. LiteLLM lets the coding agent ask for a name such as `frugal-review` instead of a model ID and maps it to a real model. On December 1 I ran two profiles. The frugal one used Claude Haiku 5.5 for the main agent and other lower-priced models for titles, reviewers and quick searches. The open-weights-only one used Qwen3 Coder Next for the main agent and open-weight models elsewhere, and its shipped config restricts fallback models to other open-weight models. I observed no fallback to a closed model in the run.

The open-weights profile's remaining check on 2.4.3 was inconclusive because the model sent a tool name over Bedrock's 64-character limit. Bedrock rejected it and nothing was sent. It passed on a rerun. Apart from that rerun, each result is a single run. I haven't metered cost per run, so I can't say what the lower-priced profiles save, if anything.

Rerun and install note. On December 17 I upgraded LiteLLM to 1.114.0, kept OpenCode 1.19.6, and re-ran four of the 14 checks on the frugal profile: plugin loaded, a send blocked, a wrong weekday blocked, steering loaded. All four passed. Installing LiteLLM without the a2a-sdk package left the proxy crashing on start until I added it; the tested install line is `uv tool install 'litellm[proxy]==1.114.0' --with 'a2a-sdk==1.4.1'`. The grid in the main text is the December 1 run on LiteLLM 1.111.1.

To repeat the setup, install LiteLLM and OpenCode from upstream (the kit works with them and ships none of their code). Start the proxy on 127.0.0.1 with an admin key (the LiteLLM setting is named `master_key`). The proxy start steps are in `adapters/opencode/README.md` in the kit, and the installer writes the OpenCode config that points at it. The example proxy config lists the models, fallbacks and role names but sets no spending limit. The cap in the test below is a LiteLLM budget setting I added on a throwaway proxy.

To test the cap, I set a limit of one millionth of a dollar on a throwaway proxy. Calls 1 and 2 were answered and call 3 returned a 429 (too many requests). The counter lives in memory, so a restart resets it, and the check lags by about one call. A plain `opencode` pointed straight at Bedrock skips the proxy and the cap, so the cap covers only sessions that go through it.

This code interacts with Amazon Bedrock, LiteLLM and OpenCode, which publish their own terms and pricing ([Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)). Confirm that your use case complies before you proceed. Only the blocking gates run in OpenCode. Other coding agents should need a similar small adapter, because each gate is a small script that reads JSON and exits 0 or 2. I haven't tested any beyond OpenCode.

## The fleet tools

### Control and messaging

- Control session and ledger. The ledger (`utils/ledger.py`) holds the asks, and `utils/now.py` folds them into one file of at most 40 lines. If it can't read the ledger it says "needs NOT READ", never "nothing waits on you". Done evidence (a path, a commit or a URL) is opt-in and off in the kit. Retiring a session writes its proof file before the tab closes.
- Doorbell. One inbox file per worker. The bell rings only if the pane shows its idle prompt on two looks a couple of seconds apart, and a busy worker's message waits. Replies come back as files, and each request keeps a ledger receipt open until the reply has real content.
- Doorbell tally. Six of the seven tasks my laptop control session sent the remote one between December 3 and 7 have a reply file, and the seventh has none.
- Idle-check caveat. The check needs the pane's foreground command on an allowed list (`kiro-cli`, `kiro-cli-chat`, `node` or `bun`; `allowed_commands` in `config/fleet.json`) and the last line to match your prompt's pattern. A loose pattern can ring a busy worker, and a strict one never rings. Two looks make a false ring less likely, not impossible. Anyone who can write to the inbox directory can steer a worker, because a model reads those files. One test uses real tmux on a private socket (`test_fleet_real_tmux_rings_idle_pane_only`), and I re-ran it on one machine, not two.
- `utils/say.py` sends one request to one idle session as a file plus a doorbell, and prints a plan unless you pass `--go`. Overdue unanswered requests appear in `ledger.py needs`. A reply file is a plain file, so a forged closing line is a known limit.
- Pending messages. A busy worker's message waits as pending and rings on `flush`. A plan more than two hours old (default `pending_ttl_minutes` 120) is marked expired instead.
- `utils/confirm.py` holds a risky action until you type back a phrase bound to its plan.
- `utils/asks.py` turns a session's "Asks for the operator" section into ledger items.
- `utils/retire.py` retires a session in one chain: mark it, collect its open work, ask for a snapshot, wait for the proof file, close the tab. Nothing happens without `--go`.
- Ledger limits. A question waiting on me must carry a recommendation. `utils/ledger_prompt.py` builds the ledger part of the restart prompt and fails if an open item is missing. The ledger is a plain file, so it works as memory but can be edited without a trace.

### Placement, sessions and restart

- Placement and sandboxes. A short list of rules decides where a session runs, not a model, and it prints its reasons. A role can be pinned local, and the day digest prints a line if the control session runs remotely, because a second copy would split the ledger. `utils/sandbox.py` gives each session its own git worktree (a second checkout of the same repo) and answers the workspace-trust prompt for those directories only.
- Continuity hook. On `PreCompact`, `PostCompact` and `SessionStart`, in active mode only, it saves open asks before a compaction and prints a reminder after. In shadow mode it writes what it would have done to `logs/continuity.jsonl`. Read that log for a few sessions, and if it names the right asks, set `"mode": "active"` in `config/continuity.json`. On Kiro CLI 3.9.0 I found all three event names in the engine. In one real session PreCompact and PostCompact fired on an automatic compaction and the PostCompact text reached the model. I did not force one.
- Context guard tiers. It prints one line when a session first crosses a tier (my example values: 70 and 85 percent) and stays quiet until the number falls 10 points. It never compacts for you. Nothing in the kit supplies the context percent, so it stays silent until you wire a status line. A sweep before compaction pulls open asks and TODO lines from the session note by fixed patterns, so a missed pattern is a missed item.
- Session sweep (`utils/session_sweep.py`). It reads every session in parallel and sorts each into working, stalled, blocked on a human, idle with open work, idle and done, or dead or status stale. It flags drift between a status file and the ledger. A session it can't read is `not checked` (exit code 3), and nobody gets a nudge on a guess. It plans at most five one-line nudges for idle sessions and sends nothing without `--go`. The kit's tests use fake session adapters, and I haven't run its copy on a real fleet.
- Restart order and pairing. `utils/workspace_restore.py` prints the order (restore local tabs, reattach remote sessions, rearrange, verify with a sweep) and runs it only with `--go`. `utils/pair.py` lets two sessions share a goal through a small signed mailbox with message budgets and a stop file. The pair directory is local, so two machines need a shared folder you trust. A peer's message is treated as data.
- `utils/remote_tabs.py` gives each tmux session on another machine a local tab. The terminal-app adapter is off by default, and I tested it only against a fake.
- Week-close sweep. One table for "is everything saved and quiet", covering repos with uncommitted tracked files or commits on no remote, plus host pressure. Exit code 3 means nothing failed but a check didn't run. The kit's tests cover it, and I haven't run the kit's version on a real week close.
- Cleanup. `fleet.py gc` removes plans, inbox files and replies older than seven days, but keeps any plan with a pending target and any plan it can't read.

### Remote machines and scheduled work

- Remote tools. `utils/remote_compute.py` drives any machine you reach over ssh that has tmux (plus your agent CLI for `start-chat`). Names are validated and user text never reaches a remote shell. Its commands:
  - `job` starts a command in a named tmux session, logs its output and records the exit code as the last log line.
  - `status` prints `done EXIT=0`, and a job without that is not a success.
  - `start-chat` starts or resumes an agent session there.
  - `peek` reads a pane without attaching.
- Receipts. `utils/receipt.py` is the generic version of the `degraded` state, with one receipt file per host so two machines never write the same path.
- Scheduled jobs. In November I retired an older scheduled bot and rebuilt three of its fifteen jobs as Kiro Crew jobs with no permission to send, enforced by each job's allowlist (the short list of tools it may call).
- Day tick. `utils/day_tick.py` runs start-of-day and end-of-day steps from a clock with no model calls and writes a digest. It is off on weekends unless you pass `--ignore-weekend` for one run. Nudges start in shadow mode, and you edit the config to take a kind live.
- Drift report, digest and watcher. The drift report lists deployed copies of my setup that are stale or missing, and the digest puts blocked sessions first. `watch.py tick`, run on a timer, records each session's state and age and flags one that looks stalled, has run too long in one turn or waits for a person. It sends and types nothing, and its thresholds are example values.

### Patch-back and deploy

- Patch-back (`utils/branch_home.py`). The remote copy of my repo can't push, which is deliberate in my setup. The tool fetches the remote branch, merges main into a worktree, runs the tests, pushes a `home/<branch>` branch and opens a merge request through the forge adapter (`glab` or `gh`; the shipped config sets none). It never pushes main, never force-pushes, and merges only with `--merge`. A `deploy` step copies the merged files back, skipping any file that changed on the remote copy.
- Protected paths. Files matching `protected_paths` block the landing unless you pass `--allow-protected`. The shipped list covers `.kiro/steering/`, `.kiro/agents/`, `.kiro/hooks/`, `hooks/`, `gate-tools.json` and `config/*gate*.json`, and not `.harness/`. It guards against accidents, not a hostile author, so reading the diff before you merge is the real control. A change to the gates themselves therefore needs a human yes.
- My deploy script for that clone (mine, not in the kit). A dirty file alone doesn't stop it. It refuses when:
  - the update changes a dirty path to different content (exit 1, listing the paths);
  - the push URL isn't disabled;
  - histories have diverged;
  - the clone is off `main` or holds commits not already upstream (matched by patch-id, a fingerprint of the change itself). That case exits 3 with a message that the remote box is ahead, and nothing ships.

  If every box commit is already upstream, it moves `main` and keeps a backup ref.

## The hook file and the skill header

The hook file that registers the gate:

```json
{
  "version": "v1",
  "hooks": [
    {
      "name": "outbound-gate",
      "description": "Draft-first: block send/post/book/delete tools unless the user approved this send (confirm token). Drafts and reads pass. Fail closed.",
      "trigger": "PreToolUse",
      "matcher": "*",
      "action": {
        "type": "command",
        "command": "python3 \"${HARNESS_HOME:-.}/hooks/outbound_gate.py\""
      },
      "timeout": 10,
      "enabled": true
    }
  ]
}
```

That is the file as the assistant profile installs it. The coder profile writes `"enabled": false`; set it to `true` to try it.

The header of the kit's `communication-gate` skill:

```yaml
---
name: communication-gate
description: 'Two-stage quality gate for outbound communications. Use when: ''CG'', ''QG'', ''comm check'', ''pre-send'', ''review email'', ''check this before sending''. Runs fact-check (hermes) then style review (calliope).'
metadata:
  agent: aletheia
  pipeline: hermes -> aletheia -> chiron -> themis
  aliases:
  - CG
  - QG
  - comm check
  - pre-send
  - review email
  - check before sending
  - quality gate
  - comm gate
  - conclave
  - run the conclave
  pii: none
---
```

## More kit tools

Three kit tools, each for a problem you may already have. Start with `standing_orders.py` if you keep repeating a correction, or `claim_check.py` if your agent says "pushed" before it has pushed.

- `utils/standing_orders.py` keeps rules you said once ("never X", "from now on Y") as data with your own quote, renders them to a steering file, and fails on an always-X against never-X pair.
- `utils/claim_check.py` checks "pushed", "committed", "created" and "merged" claims in a text against git.
- `utils/vg.py` runs six verification gates, and a gate that did not run reports NOT EXECUTED, the same rule as the sweep.
- `utils/day_tick.py` (see the fleet tools section) records a receipt per step, and a step that could not see its input is `degraded` and retried. `utils/day_digest.py show` prints what waits on you under "Needs you", and what a session already owns separately. The mode stays `shadow` until you set `act`. The steps come from your config, so keep that file writable by you only.
- `utils/reveal_check.py` is review-before-reveal. It exits non-zero if an artifact changed after its last score or the score is under the bar. It needs a `<artifact>.polish.json` score file that your own review loop writes, and without one it exits 2.
- `utils/done_check.py` lists the items a session would abandon if it stopped now. The drive-to-done skill is the habit behind it: end a task as done, parked or blocked. The stop-hook form is advice only and ships without a manifest.
- `utils/headercheck.py` checks that every code file says what it is for and how sensitive its data is, and that code folders have a README. A baseline lets an old codebase adopt it. The kit passes it on itself, and the `documented` gate of `utils/vg.py` runs it. `utils/frontmatter_gate.py` does the same for brain notes: a missing `pii` always fails.

The [kit README](https://github.com/aws-samples/sample-agent-harness-for-kiro#readme) lists the rest. Each tool has tests, and its README section says what it does not catch. The kit holds 63 utility modules and 2,661 tests (the count from the kit tree on Tuesday, December 22, 2026, run with pytest, 2,660 passed and one skipped; the tests need pytest and PyYAML, `pip install pytest==9.2.0 pyyaml==6.0.5`, and `pytest-timeout==2.4.0` is optional).

## Git hygiene and the lesson tally

- Remote-setup rules. A hook in the shared `.git/hooks` runs in every linked worktree, so my post-commit sync first checks it is in the main one. My ssh tunnel keeper (the script that holds the tunnel to the remote box) uses its own alias with agent forwarding off and a kill-switch file. When it pulls uploaded files from the remote box it copies regular files only.
- Commit paths. `utils/commit_paths.py` commits only the paths you name, through a temporary index.
- End-of-session check. `utils/dirty_gate.py` adds a hook, off by default, that records the tracked files a session writes. `end` exits 1 while one is uncommitted and unparked. It reports a dirty file but can't stop an edit, and shell edits aren't recorded.
- Lessons after the tally. Three lessons since October are outside the 27-lesson tally, which ends then: the shared-tree commit, the silently skipped OpenCode plugin and the provenance rule. Each has a test. The OpenCode plugin-loaded check and the provenance check run in my builds. The provenance check is packaging tooling the kit doesn't ship, and the dirty-file check needs the write-record hook switched on (it ships disabled).

## The assistant gates

What the post summarises, in full:

- Headless runs. If you run the agent unattended, set `HARNESS_HEADLESS=1` in each launcher. The kit doesn't detect unattended runs, and only its retro-analysis spawn sets it, for itself. With it set, the gate never honours a token and `approve.py` refuses to write one (the read-only `--show` still runs). Without it, an interactive agent that can run the approve and hold commands can approve its own send.
- Send gate and drafts. The send gate is on in the assistant profile. The outbox, destination list, cap and hold file stay inert until you configure them. The gate logs a draft tool such as `email_draft` and lets it through, so a draft written by a model that has read hostile mail can sit in your mailbox before you approve anything. A send tool such as `email_send` waits until you approve that exact call. The kit's outbox queues drafts for approval, but the gate doesn't read it.
- Approving a send. Run `python3 hooks/lib/approve.py --last --show`, read the call it shows, then run `python3 hooks/lib/approve.py --last` straight away, because `--last` approves whatever was blocked most recently. The token is single-use by default, bound to the identical call and good for two minutes (`confirm_token.ttl_seconds`). The command refuses if the blocked call is more than ten minutes old (`max_age_seconds`, default 600).
- Destination list and daily cap, which limit what a stolen approval can do. With the list on (it ships off), every recipient the gate finds must be on it, and a send with no findable recipient is blocked too. The cap counts approved sends, and an unreadable counter means no.
- Hold and expiring switch. While a hold file exists, the gate refuses every call it classes as a send, until you lift it. A separate switch pauses a scheduled agent for a set time, for "off for the weekend".
- Typed handoff and isolation. An id must match a fixed pattern, a status must come from a fixed list, and free text over the length limit is refused. Free text that passes is labelled untrusted. With `--isolate` it is wrapped in `<untrusted_data>` delimiters instead. That is off by default, and `fleet.py replies` doesn't use it yet, so free text there is still your risk.
- Advisory wrapper and shell tools. The data wrapper is advisory. My threat model rates injected text in notes (threat T8) only partly mitigated, because a model can still obey wrapped text. Shell tools that send data out are covered only by the optional egress gate, which checks a fixed list of network commands such as curl and ssh. `git push` is not on it, and the hold file does not cover shell tools.

The optional answer pipeline and the full-agent answer path are off by default and refuse any command not on an allowlist.

More detail, one bullet each:

- Replay. `utils/replay.py` replays frozen test messages through the assistant's reply function and scores them by rules, with no model involved. Run it after you change the assistant.
- The answer pipeline. The full-agent path, where a read-only headless agent researches and a drafter writes, needs `pipeline.enabled`, `ASSISTANT_PIPELINE=on` and a command on the allowed list, and the kit ships the list empty. The chat adapter has no send method. Around it sit:
  - a research contract (call and time budgets, a numbered answer, an evidence table);
  - a check that strips any link or path the run never saw (a plain string check, no network);
  - a reviewer loop you configure (the README describes three; the list ships empty) that revises once and holds a failing draft with its score table;
  - a breaker that skips a source after two failures;
  - a capability probe over the read and write tools you list (both lists ship empty) that checks each read tool works and each write tool is refused;
  - thread follow (up to three linked threads, a week back for "as discussed").

  Three switches (factory, assistant, everything) can each pause for a time without lifting the send hold, or stay off until a person turns them back on. The kit ships only a fake chat adapter, so you supply a real one, and I haven't run the pipeline against a real chat product. `research_gate.py` is not registered as a kit hook, so you register it yourself.
- Not built or not run. Approval with a key the agent can't use, such as a hardware key, would stop an interactive agent approving its own send. I have a design for it, not a build. My Kiro Crew deploy pins a copy of each agent's hook list outside the repo, and the runtime reads only that copy, so editing the working tree can't drop a gate. I read this in the deploy code and have not run it, so treat it as unverified. The kit doesn't ship it.
- What counts as a send. The approval gate, the destination list, the cap and the hold all decide from the tool's name. A tool counts as a send if its name has:
  - a word such as send, post, reply, forward, publish or delete;
  - a write verb next to a chat or mail noun, such as `add_comment`;
  - a name you list under `send_tools` in `gate-tools.json`.

  Not covered: a plain file-edit tool such as `edit_file`, and a send tool with an unusual name you haven't listed. Both pass all four. The hold pauses sends, not the agent or the doorbell. Set it with `python3 hooks/lib/hold.py on` and lift it with `off`.
- Destination fields. The gate reads recipient fields it recognises, such as `reply_to`, `bcc` and `forward_to`, and any address-shaped value outside the message text. Addresses written inside the message text aren't checked.
- Hold and switch mechanics. `python3 hooks/lib/switch.py off scheduled-agent --hours 60` pauses a scheduled agent. While it's off, that agent's gate denies every tool whose name doesn't look like a read (prefix `read`, `get_`, `list_`, `search` and similar), web tools included. A mutating tool named like a read passes. Setup needs `HARNESS_SCHEDULED_AGENT` set in the agent's launcher and the scheduled-agent hook switched on (the manifest ships it disabled).
- Expiry of the switch. Expiry is checked on read, so the file is deleted the next time it's read after the time has passed, and an unreadable file counts as off. The agent can remove the file too unless you deny it writes to `.harness/`.
- Injection strings. The tests run the same 15 injection strings against three paths: rejected in the id and status fields, labelled untrusted in free text (after the test schema's 80-character cap), and wrapped in `<untrusted_data>` delimiters under `--isolate`.
- Hash check. A hash check detects an edit to a gate file and blocks the send or commit it runs on. It covers sends and drafts (the assistant profile's outbound gate) and commits (the coder profile's commit gate), and no other tool calls. Re-running the installer accepts an edit as the new baseline, so an agent that can run the installer defeats the check.
- Stopping the write. Deny your agent writes to `hooks/`, `config/`, `gate-tools.json` and `.harness/` in its permissions. The hash check can't cover `.harness/`, which holds the hold file, approvals and counter. A shell still gets around a deny unless it's sandboxed.
- Canary. The canary script feeds the real gate a planted send and a planted injected call and checks that both are blocked. Run it from the installed project, where it also warns if the outbound gate isn't registered. Run from the kit, it shows only that the gate script works.

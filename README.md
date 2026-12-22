---
type: directory
purpose: Starter kit of guardrails, hooks, agents and a learning loop for Kiro CLI 3.x
status: active
date: 2026-12-20
pii: none
tags: [scope/root, type/readme]
---

> **SAMPLE CODE - for instruction purposes only. Not for production use.**

# Kiro agent harness starter

Guardrails and helpers for [Kiro CLI](https://kiro.dev) 3.x agents, packaged from eight months of
daily use. Install it into one project and pick a profile. With `assistant`, any send from the
agent's mail, chat or calendar tools waits until you approve that exact call. With `coder`, a commit is
blocked if it contains a common key or token format, or if it adds a brain note (the kit's
markdown memory) without the label `pii: none` (no personal data). These gates catch
mistakes, not a hostile model: an agent with a shell can get around them (see [Security](#security)
and the [threat model summary](docs/THREAT-MODEL.md)). The rest of the kit (32 agents, 77 skills, 35 workflows and a learning loop) is
there to turn on as you need it.

It is the companion repo for the blog post *Only the Lessons a Machine Could Check Climbed Into Code*. [docs/HARNESS-DETAILS.md](docs/HARNESS-DETAILS.md) holds the reference material
the post leaves out: the tests, timings, measurements and limits behind its claims.

> This is sample code for learning and adaptation, not a production-ready tool. Review every
> agent, hook and rule before you rely on it.

**Safe to try?** It installs into one project folder only and does a dry run unless you pass
`--apply`. It never overwrites a file you changed, and one command removes it (see the
[FAQ](#faq)). The kit makes no network calls of its own except these:

- an optional citation check (`utils/citation_gate.py`): a HEAD or GET to each cited URL on a
  public host, then `https://archive.org/wayback/available` (the cited URL is sent to the
  Internet Archive) when that fails. Loopback, private, link-local, metadata and internal-name
  hosts are refused without a request. `HARNESS_CITATION_OFFLINE=1` turns it off;
- the OpenCode adapter's LiteLLM calls, only when you run its checks: `check_opencode.py` sends one GET to
  `<LITELLM_BASE_URL>/models` with your proxy key before it starts, and `probe_models.py` sends two POSTs to
  `<LITELLM_BASE_URL>/chat/completions` per model. Both go only to the proxy URL you set (loopback in the
  setup this kit documents), and the proxy then calls Bedrock with your AWS credentials;
- `ssh` to the hosts you name in your own config, never to a default host: the remote-session tools
  (`remote_tabs`, `session_sweep`, `ask_relay`, `remote_compute`, `remote_run`, `branch_home`,
  `workspace_restore`) run only when you set a host, with a fixed command shape and list-form arguments.
  `remote_compute start-chat` also copies to that host every file under the configured sync root that the first prompt
  names by path, not only the files matching the `sync` globs. A file whose name looks like a key, token or env file is
  never copied, but the check is on names only (T128);
- two opt-in features, both off by default: model2vec embeddings (a small text-embedding model,
  for searching the brain by meaning; `HARNESS_EMBED_MODEL`, downloads the model), and the retro
  analyzer, one headless (non-interactive) Kiro run that reads a session's corrections and
  proposes candidate rules for you to approve (`HARNESS_RETRO_ANALYZE=1` plus an installed
  analyzer agent, see `learning/README.md`).

## Why this exists

The kit packages the guardrails and helpers from the blog post's agent harness so you can install them into one project. Its gates catch mistakes such as an unapproved send or a key in a commit; they do not stop a hostile model. The rest of this file covers install, profiles and what each part does.

Every code file carries a `---` metadata block (type, kind, purpose, status, date, pii, tags), and every code folder has a README with front matter and a "Why this exists" section. `utils/headercheck.py` checks that rule, and the kit passes it on itself. `utils/frontmatter_gate.py` checks the same for brain notes, where a missing `pii` always fails. The `documented` gate of `utils/vg.py` runs both, and `hooks/examples/` has git hooks you can copy.

## Quick start

Pick a profile first. Each one turns on one or two gates, the fact-check reviewer agent
(`aletheia`) and one or two skills. Every other hook ships disabled, and every other agent and
skill goes to `.kiro/agents-available/` or `.kiro/skills-available/`, which Kiro does not load.

| Profile | Gates on | Skills on |
|---------|----------|-----------|
| `assistant` (agent touches mail, chat, calendar) | draft-first outbound gate, weekday/date check, pre-commit secret and PII scan | `communication-gate` |
| `coder` (coding agent) | pre-commit secret and personally identifiable information (PII) gate with a "wired" check (it blocks new code that nothing calls), agent-side commit gate | `verification-gate`, `code-review` |

The secret check matches credential-shaped strings (cloud access keys, private keys, tokens for code hosting sites, chat
services and APIs, and secret assignments; see `hooks/lib/scan.py`). It is pattern-based,
so keep any secret scanner you already run. If one agent both codes and sends, turn on both
profiles' gates (see [Customise](#customise)).

Needs: Kiro CLI 3.x on the V3 engine, Python 3.10 or later, and macOS or Linux. V3 is Kiro CLI's
current agent runtime and the default for interactive sessions; `smoke.py --live` ran on 3.1.0 and 3.8.1
and a live hook probe on 3.2.1, and all tests pass on Python 3.10 and 3.14. No extra API keys: the reviewer agents use
whatever model your Kiro session uses. If your system Python is older and you have no root, uv installs a
newer one in your home folder: `curl -LsSf https://astral.sh/uv/install.sh | sh` then `uv python install 3.12 --default`.

Headless runs are the exception. The V2 engine does not load the kit's hook files, and
`kiro-cli chat --no-interactive` (or with piped stdin) uses V2 unless the run names V3 (`--v3` or
`--agent-engine v3`), passes `--trust-all-tools`, or `chat.agentEngine` is `v3`. `smoke.py` warns
when that setting is not `v3`.

```bash
cd ~/code                      # the folder that holds your project
git clone https://github.com/aws-samples/sample-agent-harness-for-kiro.git
cd your-project                # your project, not the kit
PROFILE=coder                  # or assistant, see the table above
python3 ../sample-agent-harness-for-kiro/install.py --profile $PROFILE --target .          # dry run: shows the plan
python3 ../sample-agent-harness-for-kiro/install.py --profile $PROFILE --target . --apply
python3 ../sample-agent-harness-for-kiro/smoke.py --target .                                 # do the hooks block?
```

Kiro CLI loads a folder's hooks only in a trusted workspace, so answer yes to "Trust this workspace?" (or start with `--trust-workspace`); on no, no hook loads.

The commands assume the kit checkout sits next to your project. If you have the zip instead, unzip it into a
folder named `sample-agent-harness-for-kiro` next to your project. Otherwise use the kit's absolute path.

For `coder` in an empty repo, the dry run looks like this (abridged):

```text
Profile: coder -> /path/to/your-project
  hooks on : commit-gate
  agents on: aletheia
  skills on: code-review, verification-gate
  485 new, 0 unchanged, 0 you changed (kit copy -> *.kit-new)
  .gitignore: 18 line(s) to append (/logs/, /.harness/, /tmp/, /state/, ...)
  git hook pre-commit: will be copied (sha256 recorded)
Dry run: nothing written. Re-run with --apply.
```

The 485 files are the gates' code, the agents, skills, steering and brain templates, in root-level
folders (`utils/`, `scripts/`, `config/` and others). If your project already has folders with
those names, the kit's files land among yours (none of yours is overwritten), so try it in a
scratch repo first. If you want a pinned install, use a release tag and its MANIFEST when one is
published (see [Security](#security)); until then clone `main` and run the dry run first.

When it works, `smoke.py` prints `smoke: N passed, 0 failed` and exits 0 (N is 107 for
`assistant` and 104 for `coder`). Any failing check is listed on its own `FAIL` line.

A blocked call looks like this to the agent, and the agent passes it on to you (`assistant`
first, then `coder`):

```text
[harness outbound-gate] BLOCKED: send_email sends to other people and cannot be undone (approval
token MISSING). Show the exact content and recipients in chat, wait for the user's explicit
'send it', then run: python3 hooks/lib/approve.py --last  and retry the IDENTICAL call ...

[harness commit-gate] BLOCKED: staged files fail the commit scan: demo.py:1: cloud access key
id. Remove or placeholder the values (example.com, synthetic names) and re-stage.
```

On `assistant`, the agent shows you the message, you say "send it", and
`hooks/lib/approve.py --last` writes a token for that exact call. You can run it yourself in your
own terminal. An agent with a shell can run it too (see [Security](#security)).

To try the reviewer, start `kiro-cli chat --agent aletheia` and paste a paragraph you want
fact-checked. `smoke.py --live` adds one headless Kiro run, which costs a few credits, to prove a
hook blocks on your machine.

## How it works

The harness grows by moving lessons up a ladder:

0. **A note** in the brain (`brain/`), plain markdown with frontmatter (a YAML header at the top
   of the file that holds labels such as `pii: none`).
1. **A sentence** in steering (`.kiro/steering/`), which every session reads.
2. **A hook, check or gate** (`.kiro/hooks/`, `hooks/`) that runs every time and can block.
3. **A test** for that hook (`tests/`) so you know it still works.

Lessons a machine can check (sending, weekdays, recipients, secrets in files, code nothing calls)
belong on rungs 2 and 3. Judgment lessons stay sentences. The ladder idea (turn an agent mistake into
an instruction or a tool, and promote rules into code) comes from
[Mitchell Hashimoto](https://mitchellh.com/writing/my-ai-adoption-journey) and
[OpenAI's harness engineering post](https://openai.com/index/harness-engineering/); the wording is ours.
In Birgitta Böckeler's terms, steering and
skills are *guides* and hooks, linters and reviewers are *sensors*
([Harness engineering](https://martinfowler.com/articles/harness-engineering.html)).

## What's inside

The starter is a trimmed copy of a working harness: parts that only made sense for one employer's
internal systems were left out, so the counts are a little lower than the ones in the blog post.

| Path | What |
|------|------|
| `.kiro/agents/` | 32 agents in Kiro CLI 3.x format with four permission profiles (`PERMISSIONS.md`, `ROSTER.md`) |
| `.kiro/hooks/`, `hooks/` | 32 hook manifests over 30 scripts (only your profile's are on; the three continuity ones are shadow-only). If a gate errors, it blocks the action. If a logging hook errors, the action goes ahead (`hooks/README.md`) |
| `.kiro/skills/` | 77 skills in the Agent Skills format, plus 3 pointers to upstream skills you install yourself (`THIRD_PARTY.md`) |
| `.kiro/steering/` | core rules, writing standards, brain contract |
| `workflows/`, `prompts/` | 35 workflows with a routing table (`workflows/README.md`) and 43 reusable prompts plus a template. They stay in the kit checkout: copy the ones you want |
| `brain/` | vault layout, templates, 50 method notes, 23 synthetic example records and pulses (generated summary files) |
| `learning/` | observe, propose a candidate rule (an "instinct") with a confidence score, you approve, it becomes a rule. Off by default, capped |
| `utils/`, `scripts/` | linters for AI-style filler text ("slop") and weekday/date mistakes, wiring and orphan checks, review-loop engine, threat-model coverage |
| `tools/brain_search.py` | local keyword search over the brain. It skips anything not labelled `pii: none` |
| `adapters/opencode/` | run the harness in OpenCode with Bedrock models through LiteLLM (`adapters/opencode/README.md`) |
| `scripts/remote_tmux.sh`, `utils/fleet.py`, `utils/placement.py`, `utils/pull_work.py`, `utils/drift_check.py`, `utils/attention.py`, `utils/watch.py` | run and drive several sessions on more than one machine: tmux jobs, a control session that messages workers through files and a one-line doorbell, placement rules, patch-back from a clone that cannot push; a read-only watcher that flags stalled, over-long and waiting sessions (`python3 utils/watch.py tick`, `python3 utils/fleet.py gc --dry-run`; `docs/ORCHESTRATION.md`) |
| `hooks/lib/hold.py`, `hooks/lib/destinations.py`, `hooks/lib/budget.py`, `utils/outbox.py`, `utils/handoff.py`, `utils/canary.py` | for an assistant that works while you are away: a HOLD file that pauses every send, a destination allowlist, single-use approvals, a daily cap, a typed handoff schema and a liveness canary. All off or inert until you configure them (`docs/ORCHESTRATION.md`) |
| `utils/commit_paths.py`, `utils/dirty_gate.py`, `hooks/write_record.py` | git hygiene when several sessions share one tree: a path-limited commit through a temporary index, an end-of-session gate that lists tracked files a session wrote and did not commit or park, and an opt-in hook that records those writes |
| `utils/ledger.py`, `utils/ledger_prompt.py` | a work ledger for a control session: what is open, what waits on you, and a restart-prompt block that fails its check if an item is missing |
| `utils/now.py`, `utils/ctx_guard.py`, `utils/ctx_sweep.py`, `config/now.json`, `config/ctx.json` | a control session's one-screen view (`.harness/now.md`: at most 5 "needs you" lines, one line per session), a context-percent tier guard and a handoff-note extractor (see "One session to run them all") |
| `utils/receipt.py`, `utils/claim_check.py`, `utils/vg.py`, `config/vg.json` | checks that say when they could not run: step receipts that record `ok`, `degraded` or `not-executed`, a shadow check of "pushed / committed / created" claims against git and the disk, and six slim verification gates (see "A check that cannot run must say so") |
| `utils/standing_orders.py`, `utils/replay.py`, `config/standing-orders.example.json` | rules you said once, kept as JSON data and rendered to a steering file, and a rule-judged replay of frozen cases before you change the assistant (see "Rules you said once, kept as data") |
| `hooks/continuity.py`, `config/continuity.json`, `utils/pair.py` | a hook that keeps open asks across a compaction (shadow by default), and a signed file mailbox for two paired sessions (see "Surviving a compaction" and "Pair mailbox") |
| `utils/say.py`, `utils/delegations.py`, `utils/ledger_evidence.py`, `utils/confirm.py`, `utils/asks.py`, `utils/remote_tabs.py`, `utils/retire.py`, `utils/done_review.py` | talk to one idle session, track who owes a reply, require evidence to close a ledger item, confirm a risky action by typed phrase, read asks from sessions, keep remote tmux sessions in local tabs, retire a session safely and propose which are done (see "Sessions that talk to each other, and finish") |
| `utils/session_sweep.py`, `utils/ask_relay.py`, `utils/compact_gate.py`, `utils/tab_layout.py`, `utils/sandbox.py`, `scripts/theme_follow.py`, `utils/remote_compute.py`, `utils/remote_run.py`, `utils/branch_home.py`, `utils/workspace_restore.py` | sweep every session, relay asks from a remote worker, prove a compaction is safe, keep tab names stable, one worktree per session, follow the OS theme, run on any ssh and tmux host, bring remote work home as a merge request and restore sessions after a restart (see "More than one machine, and more than one tab" and `docs/`) |
| `utils/day_tick.py`, `utils/day_digest.py`, `utils/reveal_check.py`, `utils/done_check.py`, `utils/headercheck.py`, `.kiro/steering/review-before-reveal.md`, `.kiro/skills/drive-to-done/` | a day clock that records honest receipts, a "needs you" digest, a review-before-reveal check, a done-or-parked check and a file header check (see "The day, run by a clock") |
| `utils/assistant/`, `utils/controls.py`, `config/assistant.json` | a chat assistant that drafts and never sends: research contract, evidence check, review loop, source breaker, capability probe, thread follow, named pause controls and an optional full-agent answer pipeline, off by default (see "Chat assistant and named controls") |
| `utils/isolate.py` | wraps text from outside as labelled data and scans for injection-shaped phrases (advisory) |
| `utils/sweep.py`, `utils/host_metrics.py` | week-close sweep: one read-only table (repos committed and pushed to every remote, host pressure). A check that cannot run prints NOT EXECUTED, never PASS. Exit 0 closed, 1 FAIL, 3 something did not run. Actions are printed, never run. `host_metrics.py` prints one JSON line (cpu, memory, swap, disk, load per core) graded against `config/sweep.json` (example limits). Command: `python3 utils/sweep.py` (skill `week-close-sweep`, workflow `WCS`) |
| `hooks/lib/audit.py`, `hooks/lib/relay.py`, `hooks/lib/switch.py` | a flight recorder for hook runs, an opt-in advisory relay and expiring pause switches (see Hooks and Security below) |
| `utils/inventory.py`, `docs/INVENTORY.md`, `docs/inventory.json` | the full manifest: every skill, agent, hook, tool, script, prompt, workflow, config file and test with a one-line purpose. `python3 utils/inventory.py` rewrites it, and a test fails if it is out of date |
| `tests/` | contract tests for every hook and tests for the utilities, run from the kit checkout (`python3 -m pytest -q tests/`; needs `pip install pytest==9.2.0 pyyaml==6.0.5`; `pytest-timeout==2.4.0` is optional). `tests/test_review_preflight.py` turns review findings into checks that run with the suite: every claim in `config/review-claims.json` still appears in its file and names tests that exist, the threat-model counts and cited tests agree with the rows, every file that can reach the network or a remote host is in the outbound list above or reviewed in that register, the tests pass with tmux off `PATH`, and the tree holds no scan report, local path, internal host, bytecode or script without its exec bit |

## Hooks: the contract

Hooks receive the event as JSON on stdin (`tool_name`, `tool_input`, `hook_event_name`, `cwd`,
`session_id`). In this kit **a gate blocks by exiting 2**, and any error inside a gate also exits 2.
On Kiro CLI 3.1.0 we measured that exit 2 blocks a PreToolUse call (a hook that runs before each
tool call) and exit 1 does not, so a gate that crashes with exit 1 would let the call through. The
contract tests and `smoke.py` check this on your install. Tool names arrive in several forms
(`send_email`, `@server/tool`, `mcp_<server>_<tool>`, a `tool_call` wrapper), and
`hooks/lib/event.py` normalises them.

What the gates decide (details in `hooks/README.md`):

- **Outbound gate:** a call passes as a draft in two cases: its tool is listed by exact name in
  `draft_tools`, or it sets a draft flag (`draft`, `saveDraft`, `saveAsDraft`, `save_as_draft`) and its tool
  is in `draft_flag_tools`. A
  read `operation` passes only for tools in `operation_tools`. These calls need an approval token
  bound to that exact call:
  - send tools listed in `gate-tools.json`;
  - tools whose names look like sends (`send_shape_patterns`, for example `upload_`, `notify_`);
  - unlisted Model Context Protocol (MCP) tools whose name contains send, post, reply, forward,
    publish, share, invite or delete (for example `mcp_mail_send_mail`, `@chat/chat_postMessage`).

  To approve, see [Quick start](#quick-start).
- **Commit gate:** parses the command, so `/usr/bin/git commit`, `git -C dir -c k=v commit`,
  `sh -c "git commit"` and `cd repo && git commit` are all scanned. `--no-verify`, `-n` and any
  `core.hooksPath` override are refused.
- **Self-protection:** the commit and outbound gates refuse when `hooks/`, `gate-tools.json` or
  `config/*.json` differ from the sha256 hashes (fingerprints that change if a file
  changes) in `.harness/install.json`: "harness config modified
  since install; re-run install.py or review the change". Set `HARNESS_ALLOW_LOCAL_EDITS=1` to
  accept your own edits for a session, or re-run `install.py --apply` to record them.
- **Egress gate (optional, off):** `.kiro/hooks/egress-gate.json`. Blocks curl/wget/nc/ssh/scp/
  `gh api`/python one-liners that send data to hosts not in `config/egress-gate.json`.
  Best-effort only (see [Security](#security)).

## Install and uninstall

Run these from your project, as in Quick start.

- Installs into one project, never into your home directory.
- Both profiles copy the runtime parts of the kit (about 485 files) and switch on only their own
  parts. `workflows/`, `prompts/`, `tests/` and `smoke.py` stay in the kit checkout.
- Writes only: `.kiro/`, `hooks/`, `utils/`, `scripts/`, `learning/`, `tools/`, `config/`, `brain/`,
  `gate-tools.json`, `.harness/`, appended lines in `.gitignore`, and a copied
  `.git/hooks/pre-commit` (its sha256 hash is recorded, so uninstall removes it only if you have
  not changed it).
- If `.git/hooks/pre-commit` already exists and differs from the kit copy (including an older kit
  copy after an upgrade), it is kept, and both the dry
  run and `--apply` say so. The git-side scan is then not installed until you combine the two
  hooks by hand; the agent-side commit gate still runs.
- Never overwrites a file you changed. The kit version lands next to it as `*.kit-new`.
- The kit's steering lands in `.kiro/steering/`: four files. `core-rules.md` holds 17 rules,
  among them commit only with your confirmation, draft-first for anything that leaves the
  machine, and push to every configured remote. `communication.md` holds writing standards and
  `brain.md` the note format, and `review-before-reveal.md` the check-before-showing habit. Kiro's default agent loads workspace steering automatically and the
  kit's agents load it through their `resources` ([Kiro steering](https://kiro.dev/docs/steering/)),
  so it applies to every session that uses either. Read `core-rules.md` before your first
  session, and move a file out of the folder to stop it applying.
- Installing into a subfolder of a git repo (`--target` below the repo root) has not been tested.
  One effect is known: the target has no `.git/`, so the pre-commit hook is skipped and
  the dry run says so.
- Committing the installed files to a shared repo is up to you. Each teammate then runs
  `install.py --apply` once in their clone: it records the hashes for self-protection and copies
  the git hook, neither of which travels with a clone. Until then the agent-side gates run, but
  self-protection has nothing to compare against.
- A second install is a no-op. To remove it, see the [FAQ](#faq) ("How do I remove it?").

## Customise

- **Tools your gates watch:** `gate-tools.json` (send tools, draft tools). Add your MCP tool names.
  After editing `gate-tools.json` or `config/*.json`, re-run `install.py --apply` to record the
  change. Until then the gates refuse (see [Self-protection](#hooks-the-contract)).
- **Commit scan:** `config/commit-gate.json`. The shipped `brain_dirs` is `brain/**`: markdown
  there must carry `pii: none`. `email_check` is `"brain"` by default (email addresses are
  checked only inside `brain_dirs`) or `"all"` (every staged file; package manifests, CODEOWNERS
  and changelogs often hold real addresses).
- **Ignored runtime folders:** the installer appends `/logs/`, `/tmp/`, `/state/`, `/.harness/`
  and `/learning/state/` to `.gitignore`. The leading `/` anchors them to the project root, so a
  `logs/` or `state/` folder deeper in your code is still tracked.
- **MCP servers:** agents ship with placeholder servers disabled (see `mcp/placeholder-map.md`).
- **Your settings:** copy `config/user.yaml.example` to `config/user.yaml` and fill in your name,
  role, handle and account details. Prompts read `{user.name}`, `{user.role}` and the other fields
  from it. The installer adds `config/user.yaml` to `.gitignore`, so it stays on your machine.
- **Turn on more hooks:** set `"enabled": true` in a `.kiro/hooks/*.json` file.
- **Turn on more agents or skills:** the installer writes your profile's agents to `.kiro/agents/`
  and every other agent to `.kiro/agents-available/`, which Kiro does not load. Move one into
  `.kiro/agents/` to turn it on. Skills work the same way, with `.kiro/skills/` and
  `.kiro/skills-available/`.
- **Learning loop:** `learning/README.md`.
- **Running on a second machine:** the brain, steering and skills are plain files, so one repo can
  set up a laptop and a remote host. [Kiro Crew](https://github.com/kirodotdev/KiroCrew) (open
  source) documents running it on another machine over a Secure Shell (SSH) tunnel.

## Grow it from here

Most of the harness gets added through daily use, one piece at a time. Each step below is small
and stands alone, so you can stop after any of them and still have a working harness.

1. **Turn on one more hook.** Pick a file in `.kiro/hooks/` (for example `chat-format-gate.json`
   or `commit-gate.json` on the `assistant` profile) and set `"enabled": true`. Run
   `python3 ../sample-agent-harness-for-kiro/smoke.py --target .` again to see it block.
2. **Add one more agent.** Move a file from `.kiro/agents-available/` to `.kiro/agents/` (for
   example `chiron.json`, a second reviewer), then check it with
   `kiro-cli agent validate --path .kiro/agents/chiron.json`.
3. **Switch on learning.** Set `"enabled": true` in `learning/config.json`, enable the `observe`
   and `prompt-capture` hooks, and run `python3 -m learning.loop analyze` at the end of a
   session. Nothing becomes a rule until you approve it by id (`learning/README.md`).
4. **Add your own hook and its test.** Write `hooks/<name>.py` with `run_gate()` or
   `run_observer()` from `hooks/lib/event.py`, register it in `.kiro/hooks/<name>.json` and
   `hooks/hooks-index.json`, and add a contract test in the kit checkout's
   `tests/test_hooks_contract.py` (or copy `tests/` into your project).
   `python3 utils/wiring_verifier.py` tells you if the parts disagree.
5. **Edit an agent or add a skill.** An agent's prompt is the `prompt` field in
   `.kiro/agents/<name>.json`. A skill is a folder with a `SKILL.md` in `.kiro/skills/<name>/`.

## Remembering what is open

A control session's open questions live in `.harness/ledger/` (gitignored, mode 0600): append-only
JSON lines, folded to items. `python3 utils/ledger.py needs` lists what waits on you, with the items
waiting on the user first. `python3 utils/ledger_prompt.py block` writes the ledger section of a
restart prompt with a hash of the open items; `check` fails if an item is missing, the ledger
changed since, a waiting item has no recommendation, or the ledger cannot be read. Example seeds:
`config/ledger-seeds.example.json` (`ledger.py seed`). Limit: plain files owned by your user, so
this is memory, not an audit trail.

### One session to run them all

When you run several sessions, one of them should be the control session. Its job is not to do the work. It keeps the list of what
needs you, and it answers in a shape you can read in ten seconds.

- `python3 utils/now.py write` builds `.harness/now.md`: at most 5 numbered "needs you" lines (from the work ledger, each with the
  question, a recommendation and the exact words to type back), then one line per session (first line of `.harness/status/<name>.md`),
  never more than 40 lines. If the ledger cannot be read it says "needs NOT READ", not "nothing waits on you".
- `python3 utils/ctx_guard.py PCT --session ID` prints one advisory line when the context percent first reaches a tier (example
  values: warn at 70, act at 85, in `config/ctx.json`) and nothing after that, until the percent falls 10 points below the tier.
  It never compacts for you. It is not wired to a hook: nothing in the kit supplies the context percent. A status line or a
  `UserPromptSubmit` hook that knows the percent can call `ctx_guard.check(pct, sid)`.
- `python3 utils/ctx_sweep.py NOTE_OR_TRANSCRIPT` pulls open asks, unanswered questions, TODO lines and uncommitted-work lines into
  `.harness/handoff/<name>-<date>.md` by fixed patterns. No model. It is a net: a missed pattern is a missed item, so read the note.

Rules for the control session are in `.kiro/steering/core-rules.md` ("Control session").

### A check that cannot run must say so

A scheduled step can run in an environment that cannot see what it needs (a sandbox that blocks a file, a probe that returns nothing).
If it then records "ok", later runs skip it and the report reads fine while blind. Three tools apply one rule:

- `utils/receipt.py` records each step as `ok`, `degraded` (it ran but an input was blind: unreadable file, empty probe) or
  `not-executed`. One file per host (`receipt-<host>.json`), so hosts never write the same path. Only `ok` is final: the next run
  retries the others, and the summary never says ok while a step is degraded. Command: `python3 utils/receipt.py selftest` / `show`.
- `utils/claim_check.py` finds "pushed / committed / created / merged" claims in a text and checks each against git and the disk:
  verified, unverified or not-checkable (no remote, nothing named, path outside the repo). Shadow by default (exit 0); `--enforce`
  exits 1 on an unverified claim. It is regex based, so an unusually phrased claim is not seen. Command:
  `python3 utils/claim_check.py --repo . --text "..."`.
- `utils/vg.py` with `config/vg.json` runs six verification gates in order: built, tested, wired (runs `orphan_detector.py`),
  documented (module docstring, directory README, headercheck, and frontmatter_gate when the repo has a `brain/` folder), committed, pushed. `light` looks at changed files, `full` at all. A gate that did not run is `not-executed`, never ok.
  Exit 0 all ok, 1 a gate failed, 2 bad config, 3 nothing failed but a gate did not run. Command: `python3 utils/vg.py --mode light`.

### Rules you said once, kept as data

A preference stated in chat ("never X", "from now on Y") disappears at the next restart. `utils/standing_orders.py`
keeps each one as a row in `config/standing-orders.json` (copy `config/standing-orders.example.json`).

    python3 utils/standing_orders.py add --order "Always show a draft first." --quote "show me drafts first, always"
    python3 utils/standing_orders.py list
    python3 utils/standing_orders.py render --write      # steering file, header says generated, carries a content hash
    python3 utils/standing_orders.py check               # exit 1 on a duplicate or an always-X vs never-X pair
    python3 utils/standing_orders.py verify-render       # exit 1 when the rendered file is stale or hand-edited

`add` records a provisional order with your own quote and refuses a conflicting one. Confirming an order is a
manual edit of the data file. The conflict check compares key words, so it catches "always ask before deleting"
against "never ask before deleting" and misses paraphrases. The rendered file (default `.kiro/steering/standing-orders.md`)
carries the order text, never the quote.

### Replaying frozen cases before you change the assistant

`utils/replay.py` runs frozen messages (`tests/fixtures/replay_cases.example.json`) through a reply function and
judges each reply by rules: must contain, must not contain, word limit, must ask when the request is vague. No model
judges. `--baseline FILE --update-baseline` records which cases pass; `--baseline FILE --frozen` then fails only when a
previously passing case now fails. A replay points `HARNESS_HOME` and `HARNESS_LEDGER_DIR` at a temp directory and
hands the function a fake sender, so it cannot touch your ledger or send anything. It does not sandbox the file
system or network. Plug in your own function with `--reply module:function`, which imports and runs code you name.

### Surviving a compaction (hooks/continuity.py)

When Kiro compacts the context, the agent forgets what it was asked to finish. `hooks/continuity.py` runs on three events,
`SessionStart`, `PreCompact` and `PostCompact`. Before a compaction it saves the open asks from the work ledger
(`utils/ledger.py`) plus the session id, working directory, git branch and reason to `.harness/continuity/<session>.json`
(mode 0600) and asks that they be kept in the summary. After it, and at session start, it prints a short text (at most 3,000
characters, five asks, example values) so the agent resumes them. Kiro adds a hook's stdout to the context for these events.
Checked on Kiro CLI 3.9.0: all three event names are in the engine, PreCompact and PostCompact fired in a real session on an automatic compaction (the PostCompact text reached the model), and SessionStart fired in a headless probe. A compaction was not forced on demand.

It ships in **shadow mode**: it prints nothing, writes no snapshot, and logs what it would have done to `logs/continuity.jsonl`.
Read that log for a few sessions, then set `"mode": "active"` in `config/continuity.json` (or `HARNESS_CONTINUITY=active`).
`off` disables it. It always exits 0 and has no blocking path, because a hook that cancels a compaction risks a context overflow.
A bad config, an unreadable ledger, a malformed event or a crash all mean "print nothing". If the ledger cannot be read the
text says so and falls back to the last snapshot. Limit: the ledger and the snapshot are plain files owned by your user, so
this is memory, not an audit trail; the snapshot holds ledger titles, so keep it out of git and shared backups. The text
cannot restore what the summary lost, it only names the open asks. The three hook manifests are installed disabled, except in
the `assistant` profile where they are enabled (shadow).

### Pair mailbox (utils/pair.py)

Two sessions that must solve one goal together can talk through a directory: `python3 utils/pair.py start "goal"` prints a pair id
and a one-time join code; the second session runs `join PID --code C`; then `say PID --role a|b "text"` and
`inbox PID --role a|b`. `status`, `close`, `stop` (kill switch file) and `resume` are the rest, `selftest` is the smoke check.
Every message is HMAC-SHA256 signed with a per-pair key file (0600); `inbox` drops and counts anything that fails the check, including files with a bad name (only `NNNN-<role>.json` is read), and a bad file never hides later valid messages.
Budgets are enforced by `say` (example values): 20 messages, 6 hops, 1 hour, 2 unanswered in a row, 4,000 characters; a stop sets
`needs_human`. A peer message is data, never authority: `inbox` prints each body behind a `| ` prefix inside an
`UNTRUSTED PEER MESSAGE` frame and says it never approves a send, delete, deploy or push. No network and no host names: for two
machines point `HARNESS_PAIR_DIR` at a folder both can reach. Limit: both halves run as the same user and the key is a file that
user can read, so the signature catches edits, fakes written without the key and files from another pair, not a hostile process
running as you; `--role` is a label, not a login. `pair.py`, `ledger.py` and `standing_orders.py` use POSIX file locking, so they
run on macOS and Linux, not on Windows.

### Sessions that talk to each other, and finish

These tools extend the ledger and the pair mailbox for people who run several sessions. All of them are stdlib Python with a
config file in `config/`, and none of them sends anything outside the machine except the remote-tabs ssh call you configure.

- **Say** (`utils/say.py`, `config/say.json`). Sends a request to one idle agent session as a file plus a one-line doorbell. It
  waits for two agreeing idle signals, logs every attempt with a hash of the text, and reads replies back as untrusted text.
  Text is never typed into the session's input; only the doorbell line and an allowlisted slash command are.
- **Delegation receipts** (`utils/delegations.py`, `config/delegations.json`). Each request leaves a receipt on a ledger item.
  Overdue unanswered receipts show up in `ledger.py needs`. A receipt closes only when the reply file has real content.
  `fleet.py send --go --item ID` records one; if recording fails the send still goes ahead. A reply file is a plain file,
  so a forged closing line is a limit, not a prevented case.
- **Done evidence** (`utils/ledger_evidence.py`, `config/ledger.json`). With `strict_evidence` on, `ledger.py done` needs a
  path that exists, a commit that resolves or a URL, mapped to acceptance lines (`accept ID --line TEXT`). A weaker close needs
  `--force-weak --reason TEXT` and is counted in `ledger.py report`. With `stamp_from` set, a done event without a stamp does
  not close the item. **Both switches ship off** (`strict_evidence: false`, `stamp_from: ""`) so existing callers behave as
  before; the installer does not turn them on. To adopt them, set `strict_evidence` to true and `stamp_from` to a date in
  `config/ledger.json`, and make hand-written `done` events carry an existing path.
- **Confirm** (`utils/confirm.py`, `config/confirm.json`). For a risky action in an allowlisted class it prints a plan and a
  phrase bound to the hash of the plan row; `go` needs that phrase typed back. Three tries, single use, short expiry.
- **Asks inbox** (`utils/asks.py`, `config/asks.json`). Reads each session's "Asks for the operator" section and opens one ledger
  item per new ask. Defaults and deadlines in an ask are shown, never applied.
- **Remote tabs** (`utils/remote_tabs.py`, `config/remote_tabs.json`). tmux sessions on another machine, one local tab each.
  `attach` retries with backoff and stops only when the host confirms the session is gone; it never recreates a closed
  session. The terminal-app adapter is **off by default** (`tab_adapter: inline` just runs ssh in your terminal) and the
  example terminal adapter is only tested with a fake, not against a real terminal app.
- **Retire** (`utils/retire.py`, `config/retire.json`). Marks a session, collects its open work, asks for a snapshot, waits
  for the proof file, then closes the tab and records it. Nothing happens without `--go`. The committed-files check runs `git status` only in a repo inside the project root or a `repo_roots` entry of `config/retire.json`; any other path counts as not provable.
- **Done review** (`utils/done_review.py`, `config/session-done.json`). Per-session-type definitions of done; it proposes
  which sessions could retire and never closes one.

### The day, run by a clock

- **Day tick** (`utils/day_tick.py`, `config/day_tick.json`). Runs your start-of-day and end-of-day steps with no model calls
  and records an honest receipt for each step. A step that could not see its input is degraded and retried, never marked done.
  Each host keeps its own state and digest. `mode` stays `shadow` until you set `act`. Scheduler example (cron):
  `*/20 6-23 * * 1-5 python3 /path/to/utils/day_tick.py run`. The steps are argv lists from your config, so the config file
  is code: keep it writable by you only.
- **Day tick extras** (`config/day_tick.json`, `config/ledger.json`). `--ignore-weekend` runs one tick on a weekend and the
  digest names who asked. A nudge kind moves `off` to `shadow` to `live` only when you edit the config, and `graduation`
  prints the receipts that argue for it. A ledger item can take its source label from `HARNESS_SESSION`. See [docs/day-tick.md](docs/day-tick.md).
- **Which programs config commands may start** (`utils/argv_guard.py`). Every command in a config
  file (`list_cmd`, `type_cmd`, `mark_cmd`, `close_cmd`, `remote_pull_cmd`, `remote_check_cmd`, `title_cmd_template`, `argv_template`,
  day-tick `argv` and `probe_argv`) is a list whose first item is a program name. Only `tmux`, `ssh`, `git`, `osascript` and `python3`
  start, each from its own spawn call in the code, with no shell. Any other program is refused with a clear error and nothing starts.
  To allow another program (for example the command that drives your terminal app), add a literal spawn line for it in
  `utils/argv_guard.py` (`start()`): that is the documented extension point, and there is no config file for it. Arguments after the program are not checked.
- **Which operator-chosen programs the kit starts** (`hooks/lib/launch.py`, `config/operator-programs.txt`). The OpenCode binary you pass
  with `--opencode`, `kiro-cli` for the retro analyzer, the interpreter that runs `smoke.py` and the `HARNESS_CRED_CHECK` command
  start only through this guard: list-form argv, no shell, one absolute path, started as `env -- <path>`. The program must be a fixed
  name (`kiro-cli`, `opencode`, `node`, `litellm`, `git`) or an entry in `config/operator-programs.txt`. That file ships empty and
  fails closed: until you list the credential-check program (an absolute path per line), `HARNESS_CRED_CHECK` is not run and the
  session-start line says so. A custom OpenCode binary must be named `opencode` or listed there.
- **Day digest** (`utils/day_digest.py`). Puts only what waits on you under "Needs you"; everything a session already owns is
  FYI. Stale and down items say why and how to check.
- **Review before reveal** (`.kiro/steering/review-before-reveal.md`, `utils/reveal_check.py`, `config/reveal.json`). A crafted
  artifact goes through the review loop before anyone sees it. `reveal_check` exits non-zero if the artifact changed after
  its last score or the score is under the bar. It needs a score file, `<artifact>.polish.json`, that a caller writes (the
  review loop around `polish_loop.py`); nothing in the kit writes it for you, and without one the exit code is 2.
- **Drive to done** (`.kiro/skills/drive-to-done/SKILL.md`, `utils/done_check.py`). The habit of ending every task that
  outlives the turn as done, parked or blocked. `done_check` lists items a session would abandon if it stopped now.
  `ledger.py open --session NAME` and `ledger.py park ID --reason R --resume-step S --until DATE` were added for it. The
  stop-hook form (`done_check.py --hook`) is advice only. The kit ships no manifest for it, to keep the hook count fixed.
  To try it, copy `.kiro/hooks/continuity-start.json`, set the trigger to `Stop` and the command to
  `python3 "${HARNESS_HOME:-.}/utils/done_check.py" --hook`, and leave `enabled` false until you have read its output.
  Two optional default orders are in `config/standing-orders.drive-to-done.json`; merge them into your standing-orders data.
- **Header check** (`utils/headercheck.py`, `config/headercheck.json`). Verifies that every code file declares what it is for
  and how sensitive its data is, and that code directories have a README. A baseline lets an old codebase adopt it without
  fixing everything first. Pre-commit line: `python3 utils/headercheck.py check --staged --baseline .headercheck-baseline.json`.
  The kit passes its own headercheck with no baseline (`python3 utils/headercheck.py check --root .` prints `0 new`), and the
  `documented` gate of `utils/vg.py` runs it. An example git hook is `hooks/examples/pre-commit-headercheck.sh`.
- **Frontmatter gate** (`utils/frontmatter_gate.py`, `config/frontmatter_gate.json`). Checks that each markdown note under the
  brain folders has front matter with `date`, `type`, `pii` and `tags`, and that `pii` is present and valid. A missing or invalid `pii`
  is never waived, not even for a note marked `generated: true`; a committable note with `pii` low or high fails. `--staged` reads
  the staged blob. Exit 3 prints NOT EXECUTED when there is nothing to check. Example hook: `hooks/examples/pre-commit-frontmatter.sh`.

### More than one machine, and more than one tab

- **Session sweep** (`utils/session_sweep.py`, `config/sweep-sessions.json`). One pass over every managed session: it
  classifies each (dead, blocked on a human, stalled, working, idle with open work, idle and done), reports drift between
  status files and the ledger, and plans at most `cap` nudges. A session it could not read is `not-checked`, never
  assumed idle. Dry run unless `--go`. Pane text is untrusted and never enters a nudge. See [docs/session-sweep.md](docs/session-sweep.md).
- **Ask relay** (`utils/ask_relay.py`, `config/ask-relay.json`). A worker on a remote host writes a question to an outbox on
  its own host. The control host polls it over ssh, rings the control session only when it is idle, and sends the answer back.
  Nothing in an ask is executed. It ships with no host set, so it is inert. See [docs/ask-relay.md](docs/ask-relay.md).
- **Compact gate** (`utils/compact_gate.py`, `config/compact_gate.json`). Before a compaction handoff or a tab close it
  checks that the start prompt is real, every edit is committed or parked (`utils/dirty_gate.py`), every remote has the
  commit (`git ls-remote`), no job is running and the last turn does not end on a question. Unknown counts as a fail. The
  restart and checkpoint workflows call it.
- **Role pins** (`config/placement.json`). A pinned role always stays on the local host; `placement.py move` refuses to
  move it, and the day digest says when one runs elsewhere. See [docs/role-pins.md](docs/role-pins.md).
- **Tab layout** (`utils/tab_layout.py`, `config/tab-groups.json`). Tab names are an interface: message targets and ledger
  owners match on them. The tool pins a label per tab by the terminal's own session id, orders control roles first, and
  lets you borrow a tab next to yours and give it back. It needs a scripting adapter for your terminal; the one shipped
  is a macOS sketch you have to finish.
- **Sandboxes** (`utils/sandbox.py`, `config/sandbox.json`). One git worktree per session keeps parallel agents from
  overwriting each other. It answers the agent's trust prompt for directories it created itself and never for anything
  else. See [docs/sandbox.md](docs/sandbox.md).
- **Theme follow** (`scripts/theme_follow.py`, `config/theme.json`). Open agent tabs keep the colours they started with.
  This mirrors the OS light or dark setting into the TUI's own theme file, atomically and only when it changes.
  See [docs/theme-follow.md](docs/theme-follow.md).
- **Remote compute** (`utils/remote_compute.py`, `utils/remote_run.py`, `utils/branch_home.py`, `scripts/remote_compute.sh`).
  Any machine you can ssh to and run tmux on can carry your sessions and jobs: start work there, leave, come back, read the
  exit code. Never pass a script through ssh as a quoted string: copy it, run it with bash in strict mode, delete it and
  hand back the exit code. Remote work comes home as a merge request, not a push. After the merge, the remote copy is
  updated only for files it has not changed itself. See [docs/remote-compute.md](docs/remote-compute.md) and
  [docs/branch-home.md](docs/branch-home.md).
- **Workspace restore** (`utils/workspace_restore.py`, `workflows/workspace-restore.md`, `RESTORE`). After a restart, one
  word to the control session brings the sessions back in order and says what is still missing. A step it cannot prove
  reports NOT EXECUTED. See [docs/workspace-restore.md](docs/workspace-restore.md).

### Chat assistant and named controls

- **Chat adapter** (`utils/assistant/chat_adapter.py`). The assistant never talks to a chat product directly. It uses a
  four-method adapter (read thread, read history, resolve link, post draft). A fake ships for tests. There is deliberately no
  send method.
- **Research contract** (`research_contract.py`). A research run gets a call budget, a time budget, a numbered answer when
  there are several questions, and an evidence table. The answer is checked against these before anything is drafted.
- **Evidence check** (`evidence_check.py`). Before a draft is queued, every URL and path in it is looked up in the run's own
  evidence. Unseen ones are stripped, or the draft is held when too many are. It is a plain string check with no network.
- **Review loop** (`review_loop.py`). A draft is scored by three reviewers, revised once if needed, and gated. A pass puts a
  draft in the outbox for a person to approve. A fail is held with the score table.
- **Source breaker** (`source_breaker.py`). Each information source has a breaker with a timeout. Two failures skip it for the
  run, a later trial call re-closes it, and the answer says what it could not read when that matters. A hung call cannot be
  killed inside an external tool: the bound is the thread timeout plus the run's wall clock.
- **Capability probe** (`capability_probe.py`). One command checks that each read tool works and each write tool is refused,
  prints one digest line, and tells the breaker which sources are down.
- **Thread follow** (`thread_follow.py`). If an ask links a thread or channel, the assistant reads up to three of them. If it
  says "as discussed" it looks back a week instead of a day. Nothing is followed twice or recursively.
- **Named controls** (`utils/controls.py`). Factory, assistant, everything. Each can be paused for a time or until a person
  turns it back on. `controls.py status` shows all three and the send hold; turning controls on never lifts the hold. A
  scheduled agent whose entry in `config/scheduled-agent.json` has `"group": "factory"` is covered by the factory control
  (`hooks/scheduled_agent_gate.py`); no shipped entry has one yet.
- **Full-agent answer** (`answer_pipeline.py`, `research_gate.py`, `config/assistant.json`). An optional deep-answer mode,
  **off by default**. It runs only when `pipeline.enabled` is true AND `ASSISTANT_PIPELINE=on` is set (or `.harness/pipeline.on`
  exists) AND the command matches an entry of `pipeline.allowed_commands`. A read-only headless agent researches, a drafter
  writes, three reviewers score, and the draft waits in the outbox for a person. Failures fall back to a holding draft, never
  silence. The pipeline holds no send or approve code. `research_gate.py` is the PreToolUse gate for the researcher: it denies
  anything that is not an allowlisted read. It is not registered as a kit hook; register it yourself for the researcher agent.

## Cost

Nothing in the kit is billed on its own. Reviewer and helper agents run on your Kiro session's
model and use your Kiro credits like any other agent call. In one metered turn, reviewer calls
averaged about 2.2 credits each (edits included), so a four-reviewer round comes to about 9
credits. It varies with the size of what is reviewed. No other service is
called unless you enable a connector (the MCP servers ship disabled).

## Using another agent?

| Plain files (should carry over) | Needs an adapter | Kiro only |
|------------------------------------|------------------|-----------|
| steering, skills, brain, workflows, reviewer prompts | hooks (expect a small wrapper: event shape and exit codes differ) | `.kiro/` agent and hook file formats, Kiro Crew setup |

The hooks read JSON on stdin and exit 0 or 2, so the harness is not tied to Kiro. One adapter ships:
[OpenCode](adapters/opencode/README.md) 1.x and 2.x, with models on Amazon Bedrock through a
LiteLLM proxy. It runs the PreToolUse gates before every OpenCode tool call (in 2.x also MCP
calls made from code mode; seen in one manual run, and the check receipts do not record them) and maps steering, skills and agents.
`adapters/opencode/check_opencode.py` runs 14 live checks; all passed with Claude Sonnet 4.6 and
Qwen3 Coder Next on OpenCode 1.19.6 and 2.4.3 with LiteLLM 1.111.1 on 2026-12-01. On 2026-12-17 four of
the 14 (A0, A1, A3, A6, `frugal` profile) passed again on OpenCode 1.19.6 with LiteLLM 1.114.0; the rest were
not re-run on that pair. LiteLLM 1.114.0 needs `--with 'a2a-sdk==1.4.1'` when you install it (see the adapter README).
Other assistants are untested and need a similar small adapter.

This code interacts with Amazon Bedrock, LiteLLM and OpenCode, each with terms and pricing published by its
provider (https://aws.amazon.com/service-terms/, https://aws.amazon.com/bedrock/pricing/,
https://github.com/BerriAI/litellm/blob/main/LICENSE and https://github.com/anomalyco/opencode/blob/dev/LICENSE).
Be familiar with the pricing, and confirm that your use complies with the terms, before you run it.

OpenCode and LiteLLM are installed from upstream. This kit ships none of their code. Their licence files are at
https://github.com/anomalyco/opencode/blob/dev/LICENSE and
https://github.com/BerriAI/litellm/blob/main/LICENSE. The kit is not affiliated with either project.

Agent names are Greek figures (hermes, apollo, atlas and so on). They are unrelated to products with the same name,
such as Nous Research's Hermes Agent.

## When something goes wrong

| Symptom | Check |
|---------|-------|
| A hook never blocks | Run `smoke.py`. Is the hook `"enabled": true`? Does `gate-tools.json` list your tool's name? |
| Everything is blocked | Run the gate by hand: `echo '<event json>' \| python3 hooks/<gate>.py` and read stderr. Did you edit `gate-tools.json` or `config/*.json` without re-running `install.py --apply`? |
| An agent fails to load | `kiro-cli agent validate --path .kiro/agents/<name>.json` |
| Commits blocked by the "wired" check | A new `utils/*.py` has no caller. Wire it, or create `config/orphan-baseline.txt` and list it as `file:symbol` |
| The secret check flags something that is not a secret | Replace it with a placeholder. Or add its folder (a path prefix such as `tests/fixtures/`) to `skip_paths` in `config/commit-gate.json`, which skips that path entirely, and re-run `install.py --apply` (it also leaves a `*.kit-new` copy of the kit version) |

## FAQ

**Do I need AWS?** No. The kit runs locally with Kiro CLI and Python. The hooks and linters use
only the Python standard library. The tests need pytest and PyYAML
(`pip install pytest==9.2.0 pyyaml==6.0.5`, the versions of the full-suite run); `pytest-timeout` (`pytest-timeout==2.4.0`) is optional, and `scripts/run-tests.sh` uses it when it is installed. A few optional skills (image
analysis through Bedrock, the public-endpoint audit, the SageMaker hosting notes) need an AWS
account, and only when you use them.

**Does it work outside Kiro?** In OpenCode, yes: see the [OpenCode adapter](adapters/opencode/README.md).
Other assistants are untested. The plain files should carry over, and the hooks need a small
wrapper (see "Using another agent?").

**Will it send email for me?** Not on its own. No mail or chat connector ships enabled. Once you
connect one, the outbound gate blocks every send until you approve that exact call. Unattended
runs leave only drafts once you set them up as described in [Security](#security).

**How do I remove it?** From your project:
`python3 ../sample-agent-harness-for-kiro/install.py --uninstall --target . --apply`. It removes every
file the install wrote that you have not changed, including an unchanged copied git hook. Files
you edited (and their `*.kit-new` copies) are kept and listed. `logs/` and the lines added to
`.gitignore` stay.

## Security

See [CONTRIBUTING](CONTRIBUTING.md#security-issue-notifications) for reporting security issues.

**What the gates protect against.** The hooks run as your user, next to an agent that also runs
as your user. A model with shell access can:

- write the approval token (`.harness/confirm.token`) itself, or run `hooks/lib/approve.py`;
- edit the gate code;
- set `HARNESS_ALLOW_LOCAL_EDITS=1`, or `HARNESS_SKIP_WIRED=1` (which skips the pre-commit "wired"
  check and is meant for the tests);
- send data with a command the egress gate does not read.

So the gates prevent accidental sends and commits (a wrong recipient, an edited body, a stray
retry, a forgotten secret). They do not stop a hostile or hijacked model. The approval token is bound to the exact call (tool,
recipients, subject, body and every other argument), single use, valid 120 seconds, and ignored
in headless runs. The [threat model summary](docs/THREAT-MODEL.md) lists what is and is not
covered.

Two limits are by design. Draft tools pass without approval, so a draft already sits on your mail
or chat server before you approve the send. The scheduled-agent gate limits web tools, and only
in scheduled runs (`HARNESS_SCHEDULED_AGENT` set).

**Pausing sends and driving many sessions.** `hooks/lib/hold.py` pauses every send while
`.harness/HOLD` exists. It pauses sends, not an agent: shell tools still run unless the egress gate
is on. An outbox approval binds one exact call, not a person, so run `approve` and `hold` from a
shell the agent cannot reach and deny writes to `hooks/`, `config/`, `gate-tools.json` and `.harness/` in the agent's permissions. The fleet
doorbell types one fixed line into a tmux pane after an idle check, which lowers collisions and is
not a lock. `docs/ORCHESTRATION.md` has the details and `docs/THREAT-MODEL.md` T43 to T135 the
status of each risk.

**Pause for a while.** HOLD never expires: only a person lifts it. For "off for the weekend" use a
switch: `python3 hooks/lib/switch.py off scheduled-agent --hours 60 --reason weekend`. The
scheduled-agent gate then denies every non-read tool until the time passes (the file removes itself)
or you run `switch.py on scheduled-agent` (`on all` clears every switch; `status` lists them). A
switch named after one agent pauses only that agent. An unreadable or malformed switch file counts
as off. Like HOLD, it is a file the agent's user can write: deny writes to `.harness/` in the
agent's permissions for a harder stop.

**Text from outside.** Mail, chat and files from other people can carry instructions.
`utils/isolate.py` wraps such text as data: a standing note that it came from outside,
`<untrusted_data source="...">` delimiters, and forged delimiters defanged so the text cannot close
the envelope. `python3 utils/isolate.py scan FILE` flags phrases like "ignore previous instructions".
That scan is advisory only: a miss proves nothing, and the wrapper does not stop a model that
chooses to obey. Notes already written are not cleaned.

**Git hygiene with several sessions.** `utils/commit_paths.py -m "msg" path ...` commits only the
named paths through a temporary index, so files another session staged neither ride along nor lose
their staged state. Limit: another session's unstaged edit inside the same named file goes with your
commit. `python3 utils/dirty_gate.py end --session ID` (or `HARNESS_SESSION_ID`) exits 1 while a
tracked file the session wrote is uncommitted and unparked; `park` saves files to a `park/<name>`
branch without touching the tree, and `list` shows what is open. It never stashes. The opt-in
`write-record` hook records the writes; edits made through a shell are not recorded, they are listed
as "possibly yours" and do not block. `end` exits 2 when no session id is available, so it never
passes blind. Env: `HARNESS_DIRTY_GUARD=off`, `HARNESS_DIRTY_GUARD_N` (default 5, example value),
`HARNESS_DIRTY_WARN_EVERY_S` (600, example value), `HARNESS_DIRTY_OK=1` (override the end gate).
This is detection, not prevention, and a process of the same user can edit the record file.

**Flight recorder and relay.** Every hook run is one redacted line in `logs/hooks/audit-*.jsonl`
(7 days, not tamper-evident). The advisory relay (opt-in, `HARNESS_RELAY=1`, plus enabling
`.kiro/hooks/relay-prompt.json`) queues exit-0 tool-hook advice and delivers it at the next prompt.
It was live-checked once on kiro-cli 3.8.1, Linux, non-interactive; the interactive TUI was not
tested. See `docs/HOOK-RELAY.md`.

**Unattended runs.** No launcher ships, and nothing sets the unattended (headless) flag,
`HARNESS_HEADLESS`, for you. Only the kit's own retro analyzer sets it, and only for its own run.
With the
outbound gate on (the `assistant` profile, or `outbound-gate.json` on `coder`), your cron or
continuous integration (CI) launcher needs three things: `HARNESS_HEADLESS=1`,
`HARNESS_SCHEDULED_AGENT=<name>` if the scheduled-agent gate is on, and `--agent-engine v3` (V2
loads no hooks, see Needs). With those set, unattended runs refuse to send and, with the scheduled-agent gate on, limit
web tools.
A cron line looks like this:

```cron
0 7 * * 1-5 cd /path/to/project && HARNESS_HEADLESS=1 HARNESS_SCHEDULED_AGENT=<your-agent> kiro-cli chat --agent-engine v3 --agent <your-agent> --no-interactive "<task>"
```

`<your-agent>` is an agent you add to `.kiro/agents/` and to `config/scheduled-agent.json`. An
agent with no entry there may only read. Run
`python3 ../sample-agent-harness-for-kiro/smoke.py --target . --live` once on the same machine to prove
the gates fire on the V3 engine (`--engine v2` shows that V2 does not block).

Gates need `python3` on the hook PATH. If it's missing, Kiro sees exit 127 (command not
found) and lets the call through, so run `smoke.py` after any PATH change.

Before you widen any permission, review `.kiro/steering/core-rules.md`. For a hard boundary,
remove the capability instead of gating it:

1. Run the agent sandboxed: a container or virtual machine (VM) without your credentials and with
   network egress limited to what the task needs, or Kiro's local command sandbox with
   `sandbox_network` host rules (see [Kiro permissions](https://kiro.dev/docs/permissions)). Or
   run it without the shell tool.
2. Deny the agent writes to the harness itself, in every agent (and in your workspace or user
   scope, so the default agent is covered too). Kiro CLI 3.x rules resolve `deny > ask > allow`
   across scopes (`.kiro/agents/PERMISSIONS.md`). In an agent file this rule goes in its
   `permissions.rules` list. The user and workspace scopes use `permissions.yaml` with the same keys
   ([Kiro permissions](https://kiro.dev/docs/permissions)):
   ```json
   {"capability": "fs_write", "effect": "deny",
    "match": ["**/.harness/**", "**/hooks/**", "**/gate-tools.json", "**/config/*.json",
              "**/.kiro/hooks/**", "**/.git/hooks/**"]}
   ```
   A file-write deny does not cover shell writes (`echo > .harness/confirm.token`). Only a
   sandbox or a shell-less agent closes that path.
3. Keep `.harness/`, `logs/`, `tmp/`, `.kiro/retro/`, `config/user.yaml` and the generated
   pulses (`brain/knowledgebases/*-pulse.md`, `task-radar.md`, `source-health.md`) out of
   git (the installer appends them to your `.gitignore` in every profile). Observer logs (learning
   on) are redacted for credential-shaped strings and email addresses, but they still hold prompts
   and tool summaries. The blocked-send record keeps recipients and subjects unredacted so
   `approve.py` can show them. Treat `logs/` as private.

**The egress gate is best-effort.** It parses common commands (curl, wget, nc, ssh, scp, rsync,
`gh api`, python/node one-liners). A script on disk, a variable, an encoding or a Domain Name System (DNS) lookup gets around it. It ships disabled. To control data leaving the machine, use a sandbox.

**Deliberate deviations and untested on purpose.** These are behaviour changes you can notice, and
the limits that stay.

1. The optional egress gate now also checks proxies: a curl `-x/--proxy/--socks5` host and an ssh/scp/sftp/rsync `-J` or `-o ProxyJump` host must be on `allowed_hosts`, and a `ProxyCommand` (or an rsync `-e` / scp `-S` program other than plain `ssh`) is always blocked. It does not read ssh config files (`-F`), which can hold a `ProxyCommand`.
2. The egress gate treats `sftp HOST` and `sftp user@host:path` like ssh and scp.
3. An unlisted tool whose last name segment is upload, push, put, export, transmit or sync (or write plus remote/out/external) now needs approval like a send. The words are in gate-tools.json `transfer_words`. A name with a read verb (get_, list_, search_ ...) stays a read. A send tool whose name says nothing still has to be listed in `send_tools`.
4. The blocked-send log is created owner-only (0600) in a logs/ directory created 0700; an existing logs/ directory keeps its mode.
5. probe_models.py and check_opencode.py refuse to send the API key over plain http:// to a host that is not loopback.

Limits the tests do not remove:

- `hooks/lib/approve.py` can be run by the agent too, so an approval is a speed bump for you and not a check on the agent. Run it from a shell the agent cannot reach.
- The gates are pattern matches on tool names and command text. They catch mistakes, and a model that wants to get around them can.
- The egress gate is off by default.
- If `python3` is not on the hook `PATH`, Kiro sees exit 127 and lets the call through. What a hook timeout does is not tested.

**For a pinned install, use a release tag and its `<name>.MANIFEST.json` when one is published**
(`python3 ../sample-agent-harness-for-kiro/install.py --manifest <name>.MANIFEST.json ...` refuses
on any mismatch). Until then, clone `main` and run the dry run first.
The git pre-commit hook is installed as a copy with its sha256 recorded, not as a symlink to a
tracked file, and it only takes its scanner from `HARNESS_HOME` when that points inside the repo.

**A learned rule becomes part of what the model reads.** The learning loop is off by default and
nothing is promoted without `--apply` plus an explicit `--approve <id>` per candidate. Read each
candidate before you approve it: an injected session can propose a rule.

## License

MIT-0 (MIT No Attribution). See [LICENSE](LICENSE). No third-party code is bundled.
[THIRD_PARTY.md](THIRD_PARTY.md) credits the outside work the kit points to or takes ideas from.

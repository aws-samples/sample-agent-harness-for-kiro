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

# Remote compute: run on any box you can reach with ssh and tmux

Any machine you can ssh to and run tmux on can carry your agent sessions and long jobs. You start work there, leave,
come back later and read the exit code. Nothing in the kit names a host: you set one alias in config, and every tool
stays inert until you do.

Tools: `utils/remote_compute.py` (sessions and jobs), `scripts/remote_compute.sh` (the small script that runs on the
remote host), `utils/remote_run.py` (one multi-line script), `utils/branch_home.py` (bring work back and deploy it).
Config: `config/remote_compute.json`, `config/remote_run.json`, `config/branch_home.json`. Tests:
`tests/test_remote_compute.py`, `tests/test_remote_run.py`, `tests/test_branch_home.py`.

## Set up

1. Make sure `ssh <alias> true` works without a prompt (key or agent) and that tmux is installed on the host.
2. Put the alias in `host` of `config/remote_compute.json`. Set `agent_cmd` to the command that starts your agent there.
3. Nothing to copy by hand: the first `job` installs `scripts/remote_compute.sh` at the path in `host_script` on the host.

## Daily use

| # | Command | What it does |
|---|---------|--------------|
| 1 | `remote_compute.py ls` | Sessions on the host: name, kind, attached, idle minutes, command, last line |
| 2 | `remote_compute.py job NAME -- ARGV...` | Run a job in a detached tmux session `job-NAME`, with a log and an `EXIT` line |
| 3 | `remote_compute.py status NAME` | `running`, `done EXIT=<n>` or `missing`. Done comes only from the exit file the host wrote |
| 4 | `remote_compute.py peek SESSION [LINES]` | Last lines of a pane without attaching |
| 5 | `remote_compute.py start-chat [first prompt]` | Start an agent session in tmux. The first prompt goes in a 0600 file the agent is told to read |
| 6 | `remote_compute.py attach SESSION` | Attach with a reconnect loop. It never creates the session, so one you closed on purpose stays closed |
| 7 | `remote_compute.py stop SESSION` | Kill the tmux session. The log stays |
| 8 | `remote_compute.py bring-home SESSION` | Copy the session files home and verify the counts. It never stops the remote copy |

A session you brought home has all its files. The remote copy stops only when you stop it.

## What it will not do

1. **No script as a quoted string.** A job's argv travels as a NUL-delimited file on stdin and runs as positional
   parameters, so quotes, `$(x)` and newlines arrive unchanged. For a longer script use `remote_run.py -f script.sh`: it
   copies the file, runs it with `bash -euo pipefail`, deletes it and returns the remote exit code.
2. **No secrets in sync.** Sync copies files matching the globs in config, plus (for `start-chat`) any file under the sync
   root that the first prompt names by path. It never copies a file named like a key, token or env file. The check is on
   names only, so do not name a file in a prompt that you would not copy to the host.
3. **No invented success.** If ssh itself fails the exit code is 255 and nothing changed. A command with no configured
   host says `NOT EXECUTED`.
4. **No retry of a script that ran.** `remote_run.py` retries once, and only when ssh or scp failed before the script started.

## Remote work comes home as a merge request

`branch_home.py plan BRANCH` fetches the remote branch and lists what changed, with a FLAG on every protected path.
`land BRANCH --title T` merges main into a worktree, runs the tests, pushes a `home/BRANCH` branch and opens a merge
request through the forge adapter you configure. It never pushes main and merges only with `--merge`, a pinned head sha and
a forge adapter (adapter `none` refuses). `deploy SHA` updates the remote copy afterwards, but only files the remote has not
changed itself: it compares blob ids first, and one checkout writes all the safe files or none.

## Threats

Rows T127, T128, T130, T131 and T132 in [THREAT-MODEL.md](THREAT-MODEL.md) cover command injection through names, copied secrets,
clobbered remote edits, a merge without review and a restore that claims success it cannot prove.

<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->
# Agent permission profiles (Kiro CLI 3.x)

Every agent in this folder embeds a `permissions.rules` block built from ONE of four profiles.
Rules resolve `deny > ask > allow` across all scopes (user, workspace, agent, session), so an
agent's own `allow` can never widen a `deny` set anywhere else. A subagent's call runs without a
prompt only when the PARENT session's policy also allows it.

The per-agent profile is listed in `ROSTER.md` and in `../../agents-index.json`.

## Rules shared by all four profiles

| # | Capability | Effect | Match |
|---|------------|--------|-------|
| 1 | fs_read | allow | everything (no fs_read deny globs: they make grep/file search fail closed) |
| 2 | web_search, web_fetch | allow | everything |
| 3 | fs_write | deny | `.env*`, `secrets/**`, `*.pem`, `*.key`, `.ssh/**`, `.aws/credentials` |
| 4 | shell | deny | force-push, `reset --hard`, `clean -f`, `branch -D`, `rm -rf /` or `~`, `sudo`, `terraform destroy`, `cdk destroy`, `kubectl delete` |
| 5 | mcp | allow | read-shaped tools (`*/search*`, `*/get_*`, `*/list_*`, `*/read*`, `*/fetch*`, ...) |
| 6 | subagent | allow only the agent's delegation list | otherwise deny |

## The four profiles

| # | Profile | Writes | Shell | Send-shaped MCP tools |
|---|---------|--------|-------|-----------------------|
| 1 | reviewer-readonly | denied everywhere (`fs_write ** deny`), except an explicit output folder for a few agents (e.g. `**/agent-out/**`) via `exclude` | only the listed scanner/verifier commands; `git commit`, `git push`, `rm`, `mv`, `curl`, `wget` denied | denied, plus `create_*`/`update_*`/`edit_*` |
| 2 | researcher | only under the agent's research/output folders | read-only git and the listed commands; `git commit`/`git push`/`rm` denied | denied |
| 3 | builder | the workspace (or the agent's folders) | dev baseline (git status/diff/add, tests) plus the listed commands; deploys and `git push` **ask** | denied |
| 4 | orchestrator | the workspace (or the agent's folders) | dev baseline; deploys and `git push` **ask** | **ask**, and the outbound-gate hook still requires a confirm token |

Why profiles: the source harness gave twelve agents an auto-approve-everything list, including
read-only reviewers that only need to read. A reviewer that cannot write or post is the strongest
guarantee that a review step never changes the thing it reviews.

## Notes and limits

- Shell match patterns support `*` only; compound commands (`;`, `&&`, `|`) are split and each
  part is checked. Patterns cannot tell a read from a write.
- A `deny` hands the agent a reason and it keeps working; an `ask` parks the run until a human
  answers. Unattended agents (the channel crew agent, scheduled jobs) should avoid `ask` paths:
  run them with `HARNESS_SCHEDULED_AGENT` set so `hooks/scheduled_agent_gate.py` refuses instead.
- `subagent` rules control only whether a subagent may start without a prompt; the subagent's
  own tool calls are still checked against the parent's policy.
- Kiro hard-codes some invariants no rule can change (for example writes to `.kiro/settings/` are
  always denied and writes to `.kiro/agents/` and `.kiro/hooks/` always ask).

Sources: see `SCHEMA-SOURCES.md`.

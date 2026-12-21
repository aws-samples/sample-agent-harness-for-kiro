---
name: sso-refresh
description: 'Refresh an interactive SSO session (and the AWS credentials that depend on it) with one word: `auth`. Use when the user says ''auth'', ''authenticate'', ''refresh sso'', ''my session expired'', or a CLI/MCP call returns 401/302 to a login page. `auth` pops a NEW terminal window that has already started your SSO login; the user types their password and touches their security key there. An agent cannot complete an interactive MFA login, so it only launches the window and then verifies.'
metadata:
  agent: zeus
  pii: none
  connectors: []
  tags:
  - type/skill
  - topic/auth
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# sso-refresh: one-word re-auth in a fresh window

## Why this exists
Interactive SSO with a hardware key needs a TTY and a physical touch. An agent has neither.
So the agent's job is to **launch** the login where the user can complete it and then
**verify** the session is live before claiming success. It never "runs the login itself".

## What `auth` does
`auth` (a shell function that calls your `<sso-refresh launcher>`) opens a small terminal window
that has already started:
1. `<sso-login>` (interactive: password + security-key touch).
2. A refresh signal for long-running MCP servers that cache the session (for example touch a
   marker file your MCP host watches, if you run one, so SSO-backed servers restart within one tick).
3. `<aws-creds-refresh>` for ONE named profile (account and role from `config/user.yaml`).
   Write only that profile. Never redirect a tool's output over `~/.aws/credentials`: a failed
   refresh then leaves an empty file and wipes every other profile.
4. An optional background brain sync (skip with `HARNESS_SKIP_SYNC=1`).

If the SSO client writes a shared cookie file, every existing shell and the agent see the new
session at once, so the user never has to "log in again in the other tab".

## How the agent uses it
- On a 401/302 or when the user says `auth`: run your `<sso-refresh launcher>`,
  then tell the user to finish in the popped window.
- After the user confirms, VERIFY with a probe against a service that needs the session:
  ```bash
  curl -s -o /dev/null -w "%{http_code}" -b "$SSO_COOKIE_FILE" "$SSO_PROBE_URL"   # 200 live, 302 expired
  ```
- Report the probe result. "The window opened" is not "auth done".

## Mechanism notes
- **SSH vs HTTPS**: git over SSH may keep working while HTTPS APIs (issues, merge requests)
  fail on an expired session. Probe the layer you need.
- **Name the rejecting layer** before naming a cause: SSO cookie, API token, or network.
- **Keep-warm (optional)**: a scheduled non-interactive refresh can keep a session warm where
  your SSO client supports it; a full expiry still needs the interactive step.

## Variants
- `auth remote` - run the same steps on a remote dev box over `ssh -t` (see `remote-port`).
- `auth all` - laptop then remote box in one window, composed from the same step blocks so the
  two can never drift. If the first login fails, stop: never run the second half on a dead session.
- `auth-inline` - run the login in the current shell.
- Unknown target -> refuse with exit 2, never silently the wrong host.
- Non-macOS -> run inline (no terminal to pop).

## Files
- `<sso-refresh launcher>` (optional, bring your own; targets `local` | `remote` | `all`)
- `<sso shell functions>` (optional, bring your own; defines `auth`, `auth-remote`, `auth-all`, `auth-inline`; sourced by your shell rc)

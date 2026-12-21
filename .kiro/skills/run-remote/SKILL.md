---
name: run-remote
description: 'Delegate a task to an always-on remote agent host (for example Kiro Crew on a dev box) and verify it actually completed. Use when: ''run this remotely'', ''@run-remote'', ''delegate to the crew'', ''run on the remote box'', ''walk-away run''. Uses a synchronous one-turn session inside tmux plus an artifact verification phase; it never trusts a spawn''s self-reported done.'
metadata:
  agent: zeus
  pipeline: recover host -> tmux + sync one-turn delegate -> verify (artifact + token + commit) -> optional push
  pii: none
  connectors: []
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# run-remote: delegation you can walk away from

Delegate a task to a remote agent host and **prove it finished**.

## The engine
`scripts/run-remote.sh --agent <A> --task "<one-turn task>" --artifact <path> --contains <TOKEN> [--branch B] [--push]`

1. **Ensure host + gateway are up** (fail closed if the posture check fails).
2. **Per-run branch** on the remote clone.
3. **Delegate in a detached tmux session running a SYNCHRONOUS agent chat**, one turn, no in-turn
   `sleep`. Async spawn modes may report success when the work did not finish; treat any async
   "done" as UNVERIFIED until the verify phase passes.
4. **Walk away**: tmux survives a disconnect.
5. **Verify**: the artifact exists, is non-empty, contains the token and is committed on the
   branch. The agent's own "done" is never the evidence.
6. **Optional `--push`** of the per-run branch. A human merges.

## Why this pattern
- Long-running shells held inside one tool call can crash some agent runtimes; the agent then
  misreads the crash as a denial and stops, while the job is marked delivered.
- Phrase the task as "do all steps in ONE turn, no sleeps". The engine appends this.

## Honest boundaries
- An interactive SSO step on the host still needs the human (see `sso-refresh`). The recover step
  pauses with the exact command; it never fakes auth.
- Mutating tools on a headless host may need an explicit trust setting armed once by the user.
- **Produce to git only.** No outbound tools on the host; outbound messages stay draft-first on
  the user's own machine.

## Definition of done
A run is DONE only when the verify step exits 0 (token present and committed on the per-run branch).

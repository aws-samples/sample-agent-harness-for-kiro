---
name: compact-protocol
description: 'The pre-compaction handoff ritual, codified so it never has to be retyped. Use when: ''compact'', ''CL'', ''compact protocol'', ''compact loop'', ''let''s compact'', ''run the compact'', or when context is low and the user wants a clean handoff before compaction/restart. Runs: document everything -> commit + push ALL open changes (every repo in play, correct remote) -> verify the plan/backlog SSOT is current -> write a paste-able start prompt -> run EOS -> re-present the start prompt. Baking the active mechanisms (auth, gl-api, build loop) into the start prompt so the next session resumes instantly.'
metadata:
  agent: zeus
  pii: none
  tags:
  - type/skill
  - topic/session-lifecycle
  - scope/global
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# compact-protocol (CL): clean handoff before compaction

The exact sequence to run before a context compaction/restart so no state is lost and the
next session resumes in one paste. Triggered by "compact" / "CL" so it is never retyped.

## The sequence (run in order; each step is a gate)
1. **Verify auth / session.** If any API (glab/gl-api, etc.) 302s, run `auth` first: a
   dead session mid-handoff loses writes.
2. **Document everything.** Update the plan's single source of truth (e.g. the project's
   a status doc such as `docs/STATUS.md` if you keep one): what merged, current backlog, the NEXT item, active mechanisms.
3. **Commit + push ALL open changes, EVERY repo in play.**
   - Stage only OWN files (never `git add .` in a multi-writer tree; leave pre-session churn).
   - **Use the CORRECT remote per repo**: verify with `git remote -v`. (Lesson: two repos in
     play can use different remote names, e.g. `gitlab` vs `origin`. A wrong remote name looks
     like a failing push but is a no-op.)
   - A pre-commit PII/secret hook may BLOCK internal URLs/host names: de-tokenize
     (`<git-host>` -> "the internal forge", personal names -> roles) and re-commit. Never `--no-verify`.
4. **Confirm the plan is set up.** Backlog lives in the issue tracker (single source of
   truth), every item documented, the next item named. For a forge-hosted project that's its issues.
5. **Write the start prompt** via the engine: one slugged, self-describing file per
   session (NOT a bare `tmp/start-prompt.md`, which isn't self-describing and clobbers a
   prior session's resume):
   ```bash
   python3 utils/restart_prep.py start-prompt "{one-line resume task name}"
   ```
   -> `tmp/start-prompt-{YYYY-MM-DDTHHMM}-{slug}.md` (timestamp prefix, slug suffix; newest
   wins via `latest_start_prompt()`). Fill in every `FILL_IN`. It MUST bake in: repo HEADs,
   the active mechanisms (how `auth` works, how `gl-api`/the build loop works, so they are
   not re-derived), the backlog state, and the NEXT concrete step.
6. **Run EOS** (the end-of-session workflow). Project Scope Gate: if CWD is a non-harness
   project, run BASE eos (git + session snapshot + deferred) + the harness
   Context Overlay: NOT a full harness brain-sync/backup.
7. **Re-present the start prompt** after EOS completes (so it is the last thing on screen,
   ready to paste into the next session).

## Invariants (carry from steering)
- Draft-first on any outbound; this ritual writes local files + commits only, nothing is sent.
- Commit + push after the work, to ALL configured remotes, correct names.
- The start prompt is a RESUME CONTRACT: anything not written to a durable place (STATUS,
  issues, the start prompt) is lost after compaction: write it down before, not after.

## One-liner
"compact" / "CL" -> steps 1-7 above. Present the start prompt, run EOS, present it again.

## Related
- `end-of-session` skill (EOS, step 6) · `sso-refresh` (step 1) · your forge/API
  helpers (the mechanisms to bake into the start prompt) · `context-checkpoint` (CC,
  a lighter mid-session save: compact-protocol is the heavier pre-compaction version).

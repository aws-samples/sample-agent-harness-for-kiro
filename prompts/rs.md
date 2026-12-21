---
date: 2026-10-15
type: kiro-prompt
acronym: RS
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# RS: Restart (prepare for a machine / browser / session restart)

You are preparing for an imminent **restart**: the user is about to reboot their machine,
restart the browser, kill the session, or otherwise lose all in-memory state. Unlike EOS
(a full end-of-day wind-down), a restart is a **mid-flight interruption**: the user intends to
come straight back and resume the exact same work. The single job of RS is **zero information
loss**: everything documented, committed, and pushed where applicable, with a paste-able start
prompt that points (with full absolute paths) at where everything lives, so the next session is
productive in seconds.

RS is deliberately **leaner than EOS**: it SKIPS the heavy end-of-day enrichment (instinct
consolidation, brain backup to S3, the task tracker commit sync, field insight touch, delivery-outcome capture,
relationship intelligence, team-OOO look-ahead). Those are daily-cadence concerns; a restart
just needs state preserved and resumable. If the user actually wants the full wind-down, they
should run EOS, not RS.

## Trigger
"RS", "restart", "restart process", "restart workflow", "I need to restart my machine",
"I'm going to reboot", "prep for restart", "about to restart", "save state for restart".
(EOS no longer claims these: RS owns the restart family; EOS owns end-session/wrap-up/snapshot.)

## Step 0: Context Budget Check (MANDATORY FIRST STEP)

Before doing anything else, assess how much of the context window is consumed, because that
determines how much runway remains to do the RS work itself and how urgent the restart is.

1. Report the **live context usage** as surfaced by the client's context-usage indicator
   (`chat.enableContextUsageIndicator`). State it honestly as the agent's self-reported figure,
   e.g. `🧠 Context: ~68% used (self-reported)`. If the live figure is genuinely unavailable,
   say so: do NOT fabricate a number.
2. Report the **static overhead estimate** as a cross-check:
   ```bash
   python3 utils/restart_prep.py context
   ```
3. Interpret and SET THE EXECUTION ORDER for the rest of RS:
   - **< 50%**: plenty of runway. Run Steps 1→2→3→4 in order; do a thorough RS.
   - **50–80%**: adequate: same order, but keep generated docs concise.
   - **≥ 80% (TIGHT)**: **re-order: do the irreversible-loss steps FIRST.** Jump to Step 3
     (commit+push) and Step 4 (start-prompt) IMMEDIATELY, THEN come back and do Step 1–2
     (capture + document). Warn: "Context is tight (~N%): committing state + writing the start
     prompt first, then documenting." If context is so near the limit that RS itself may be
     truncated, run the **Panic Path** (below) and stop.
4. This step's output is the first line of the final RS summary.

### Panic Path (only if context is critically full and RS may not finish)
Deterministic, near-zero-token: (a) `python3 utils/restart_prep.py start-prompt` (captures git
state with no model tokens), (b) commit + push session files via `commit_session`, (c) emit the
final summary with **Safe to restart? ⚠️ "minimal RS: committed + start-prompt written, full
narrative deferred; run RS again or EOS next session for the full note."** Skip the prose note.

## Step 1: Capture In-Flight State (what were we doing?)

Reconstruct the exact working state so the start prompt is accurate:
- Read the active `todo_list` (if any): incomplete items are the spine of the resume.
- `git status` + `git diff --stat` in the current project: what's changed but uncommitted.
- Recent session context: the last concrete action, the next concrete step, any pending
  decision or blocker.
- Identify every artifact produced this session and its **absolute path**.

## Step 2: Document (durable, before any commit)

Write the session state to a **committable** doc so it survives in git:
`docs/session-summary-YYYY-MM-DD-restart.md` (this is the artifact handed to the commit step).
Must include: what we worked on, what's done, what's open, and a **Resources & where they live**
section with FULL ABSOLUTE PATHS to every relevant file. (In the harness vault, ALSO write the
frontmattered brain session-note as local enrichment, see the harness workflow Addition B, but the
*committable* doc is the one that goes to git, because the brain note is gitignored.)

## Step 3: Commit & Push (the irreversible-loss guard)

Per selective-staging rules, commit the work produced this session (only those files) with a
proper conventional-commit message, then push to ALL remotes. This is the step a restart would
otherwise destroy, so it is non-negotiable whenever there are committable changes.
- **Push the CURRENT branch, not a hardcoded `main`.** Resolve it:
  `BR=$(git rev-parse --abbrev-ref HEAD)`; push `$BR` to each remote.
- **Verify before claiming success**: after pushing, confirm the local branch-tip SHA exists on
  each remote (`git rev-parse $BR` == `git rev-parse $remote/$BR`). An unconfirmed/no-op push
  must force a ⚠️ verdict in Step 5, never a false green.
- Brain/gitignored content is NOT committed: it persists on local disk (survives a reboot) via
  its own backup path. Never `git add` a gitignored path (e.g. the brain session-note); hand the
  committable `docs/…-restart.md` to the commit step, not the brain note.
- Invoking RS **is** explicit approval to commit + push the session's own work (same principle as
  VG gates 6–7). Do not re-ask. Still: never stage unrelated in-flight files.

## Step 4: Write the Start Prompt (the resume key)

Write a slugged `tmp/start-prompt-{YYYY-MM-DDTHHMM}.md` (one per session, never overwrites a
prior session's; `restart_prep.py start-prompt` prints the exact path): first-person, literally paste-able as the next session's first
user message. This is the most important RS artifact. It MUST contain **full absolute paths** so
nothing has to be re-discovered. Scaffold it with `python3 utils/restart_prep.py start-prompt`
(pre-fills vault root, git branch+hash, latest session note), then replace every `FILL_IN`:

```markdown
---
generated: {ISO timestamp}
kind: restart
session_ref: {absolute path to the committable restart summary / brain note}
context_at_restart: {N% self-reported}
---
# Resume after restart: {one-line task name}

## What I was doing
{2-5 sentences of concrete context: enough to rebuild the mental model cold}

## Read these FIRST (full paths)
- {ABSOLUTE path}: {why it matters / what's in it}
- {ABSOLUTE path}: {why}

## State at restart
- Branch: {git branch} @ {short commit hash} (pushed? {yes/no, from Step 3 verification})
- Uncommitted: {none | list}
- Open todo items: {list, or "see active todo_list"}

## Decisions / constraints already made
- {bullet}

## Next concrete step
{the literal next action: a command, a file to edit, a question to answer}

## Open questions / blockers
- {bullet, or "none"}
```
Before finishing, grep the file for `FILL_IN`: if any remain, the start prompt is incomplete and
Step 5 MUST emit ⚠️, not ✅.

## Step 5: Final RS Summary (MUST be last, exact block)

```
## RS (Restart) Summary
- 🧠 Context at restart: ~{N}% self-reported ({overhead est}% static overhead)
- Committed & pushed: {N} files to branch {BR}. {remote1} ✅/⚠️, {remote2} ✅/⚠️  (or "nothing to commit")
- Session doc (committable): {✅ absolute path to docs/…-restart.md | ❌}
- Brain note (local, the harness only): {✅ absolute path | n/a}
- Start prompt: ✅ {absolute path to tmp/start-prompt.md} (no FILL_IN remaining)
- Uncommitted carried: {none | list}
- Brain/gitignored state: {persisted on local disk. Survives reboot; NOT re-backed-up this RS}

### To resume after restart
Paste the contents of {absolute path to tmp/start-prompt.md} as your first message,
or just say "resume" and I'll read it.

### Safe to restart?
{✅ YES: safe for a reboot / browser / session restart: every committable change is PUSH-VERIFIED
 to all remotes, the start prompt exists with no FILL_IN, and the session doc is written. Local
 brain/disk state survives the reboot.
 | ⚠️ CAUTION: {what is still at risk and why: e.g. push to {remote} unconfirmed, FILL_IN left in
 start prompt, uncommitted files X/Y}}
```

The final line (**Safe to restart?**) is mandatory and is the explicit go/no-go the user asked
for. Say ✅ YES ONLY when ALL hold: (a) every committable change is push-verified on all remotes
(Step 3 SHA check), (b) the latest slugged `tmp/start-prompt-*.md` (via `restart_prep.latest_start_prompt()`) exists with zero `FILL_IN`, (c) the committable
session doc is written. Otherwise ⚠️ and name the gap. Scope the ✅ honestly: it certifies safety
for a restart/reboot (local disk survives), NOT against disk failure or a fresh clone: that needs
EOS's full backup.

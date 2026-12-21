---
date: 2026-10-15
type: workflow
acronym: RS
base_prompt: prompts/rs.md
aliases:
- restart
- restart process
- restart workflow
- i need to restart my machine
- i'm going to reboot
- prep for restart
- about to restart
- save state for restart
- restart prep
tags:
- type/workflow
- status/active
agents:
  primary: zeus
  pipeline:
  - zeus
pii: none
tier: session
needs: []
description: 'Restart prep: context-budget ordering, commit and push-verify by SHA, self-contained start prompt, go/no-go line.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Restart (RS)

> Base: Read and execute `prompts/rs.md` first, then apply the harness additions below.

A **restart** is a mid-flight interruption (machine reboot, browser restart, session kill) where
the user intends to resume the exact same work immediately. RS guarantees zero information loss:
document → commit → push → start-prompt, with full absolute-path pointers. It is intentionally a
**subset of EOS**: see the Restart vs EOS table below. If the user wants the full daily
wind-down (instincts, S3 backup, the task tracker sync, field insight, relationship
intelligence), that is EOS, not RS.

## Restart (RS) vs End of Session (EOS)

| Concern | RS (Restart) | EOS (End of Session) |
|---|---|---|
| Context-budget check FIRST | ✅ Step 0 | ❌ |
| Document session state | ✅ (lean note) | ✅ (full session note) |
| Commit + push session work | ✅ | ✅ |
| Start prompt w/ absolute paths | ✅ always (if work in-flight) | ✅ only if resume criteria met |
| Mark the task list / backlog reconcile | ⏭️ skip (fast) | ✅ |
| Instinct consolidation / evolution | ⏭️ skip | ✅ |
| Brain backup (local + S3) | ⏭️ skip (note the gitignored-state line only) | ✅ |
| the task tracker commit sync, field insight, delivery outcomes | ⏭️ skip | ✅ |
| Relationship intelligence, team OOO | ⏭️ skip | ✅ |
| Final go/no-go "Safe to restart?" line | ✅ | ❌ |

If `>80%` context at Step 0, RS is even leaner: commit+push+start-prompt first, then the note.

## Project Scope Gate (checked before Step 0 of the base prompt)

Determine if CWD is the harness vault:
```bash
HARNESS_HOME="$HARNESS_HOME"
[ "$(pwd)" = "$HARNESS_HOME" ] && echo "the harness vault" || echo "OTHER_PROJECT: $(basename "$(pwd)")"
```
- **If CWD ≠ the harness vault**: run the base `rs.md` prompt against the *current* project (git status,
  committable session summary doc, commit+push of the current branch, start prompt). Do not run
  the harness brain additions below.
- **If CWD = the harness vault**: run the base prompt + the harness additions below.

## Step 0.5: Lock Check (the harness vault only, right after the context check)

RS shares EOS's session writers, `commit_session`, and `tmp/last-eos.json`, so it must not race a
concurrent SOS/EOS. Check the lock:
```python
from utils.session_lock import is_workflow_locked, workflow_lock
lock = is_workflow_locked()
```
- **If locked** by another SOS/EOS: run **Slim RS**: write the committable session doc +
  `tmp/start-prompt.md` and commit ONLY those (via `commit_session`), skip the brain-sync-adjacent
  additions, and note in the summary: "Slim RS. {holder} holds the lock." The start prompt and
  push still happen (zero-loss is preserved); only the heavier the harness additions are skipped.
- **If not locked**: acquire `workflow_lock("rs")` for the commit+push section and run full RS.

## Harness Additions

### Addition 0: Compact gate (before the go/no-go line)

Before you print the line that says it is safe to compact, run `python3 utils/compact_gate.py check`. Exit 0 means every
check passed. Exit 1 or 3 means do not compact: each failing line names the action. When the tab is about to close, run
`python3 utils/compact_gate.py check --close`. Unknown counts as a fail, so a git timeout never reads as pushed.

### Addition A: Context check helper (Step 0)
Use the shared helper for a consistent, honest context read:
```bash
python3 utils/restart_prep.py context
```
This prints the static-overhead estimate (`get_context_budget`) and a guidance band. Combine it
with the live self-reported % from the context-usage indicator for Step 0's output line. The
helper never fabricates a live %: it only reports the deterministic static estimate.

### Addition B: Document: committable doc + brain note (Step 2)
Write BOTH, in this order (note first so the start prompt can reference it):
1. **Committable** `docs/session-summary-YYYY-MM-DD-restart.md`: this is the artifact handed to
   `commit_session` (it lives in git; the brain note does not).
2. **Brain note** (local enrichment, gitignored, indexed + survives on disk) via the standard
   writers:
```python
from utils.session import write_session
from utils.session_note import write_session_note
data = {
    "timestamp": "<ISO>",
    "commit": "<short hash + subject>",
    "completed": [...],      # verbatim, verified
    "open_items": [...],     # verbatim
    "notes": "RESTART prep: resuming same work next session",
    "kind": "restart",
}
session_path = write_session(data)          # sessions/*.json + tmp/last-eos.json
note_path = write_session_note(data)        # knowledgebases/session-notes/*.md (gitignored, indexed)
```
Report the committable doc path AND both of these absolute paths in the summary. These are the
same writers EOS uses: RS reuses them, it does not reinvent session persistence.

### Addition C: Commit + push (Step 3) via the session-lock helper
```python
from utils.session_lock import commit_session
commit_session(session_path, docs_restart_summary_path)   # pass the COMMITTABLE doc, never the gitignored brain note
```
`commit_session` stages the session files + the committable doc, commits, and pushes. Then run the
**branch-aware** push verification (not hardcoded `main`):
```bash
BR=$(git rev-parse --abbrev-ref HEAD)
for remote in $(git remote); do
  git push "$remote" "$BR" 2>&1
  if [ "$(git rev-parse "$BR")" = "$(git rev-parse "$remote/$BR" 2>/dev/null)" ]; then
    echo "✅ $remote/$BR verified"
  else
    echo "⚠️ $remote/$BR NOT verified: forces ⚠️ verdict"
  fi
done
```
Any unverified remote forces the Step 5 verdict to ⚠️ (never a false ✅).

### Addition D: Start prompt (Step 4)
Generate the scaffold with the helper, then fill it in with the real in-flight state:
```bash
python3 utils/restart_prep.py start-prompt   # writes a slugged tmp/start-prompt-{YYYY-MM-DDTHHMM}.md skeleton (one per session, no overwrite) w/ absolute paths pre-filled: prints the exact path
```
Then edit `tmp/start-prompt.md` to add the concrete "What I was doing / Next concrete step /
Open questions" content. The helper pre-fills git branch+hash, the session-note path, and the
vault root so no path has to be hand-typed. ALWAYS use absolute paths (the user may `cd` elsewhere
after restart).

### Addition E: Gitignored-state line (Step 5)
The brain (`knowledgebases/`, `people/`, `projects/`, etc.) is gitignored and NOT committed. RS
does not run the S3/documents backup (that's EOS). In the summary's "Brain/gitignored state"
line, state honestly: "persisted locally on disk (survives restart); NOT re-backed-up this RS:
run EOS for a full backup." A machine reboot does not lose local disk content, so this is safe;
only a disk failure would need the EOS backup, which the user can run explicitly if worried.

### Addition F: Ledger block for a control session (Step 4, only if the session keeps a ledger)
A control session that collects asks for the user keeps them in the work ledger
(`python3 utils/ledger.py needs`). Do not write that section of the start prompt from memory.
Generate it, append it to the start prompt, then check the finished file:
```bash
python3 utils/ledger_prompt.py block >> tmp/start-prompt.md
python3 utils/ledger_prompt.py check tmp/start-prompt.md --require
```
`check` fails (exit 1) when an open item is missing from the prompt, the ledger changed after the
block was written, a waiting item has no recommendation, or the ledger cannot be read. Any failure
forces the go/no-go line to ⚠. A session with no ledger skips this addition.

## Output
- `🧠` context read (live self-reported + static estimate): first line
- `knowledgebases/session-notes/YYYY-MM-DDTHHMM-session.md` (the harness) or
  `docs/session-summary-YYYY-MM-DD-restart.md` (other project): absolute path reported
- `sessions/YYYY-MM-DDTHHMM-session.json` + `tmp/last-eos.json` (the harness)
- All session work committed + pushed to all remotes (verified)
- `tmp/start-prompt.md` with full absolute-path pointers: absolute path reported
- Final **RS Summary** block ending in the mandatory **Safe to restart? ✅/⚠️** go/no-go line

---
name: session-resume
description: 'Resume a PREVIOUS Kiro session by its id in a fresh tab: find it (v2 + V3/KAS layouts), name this tab after it, read its handoff/start prompt and plan, sanity-check them against live git, then either start on the handoff''s next step or ask targeted questions. Use when the user says: ''kick off: <sid>'', ''KO <sid>'', ''resume session <sid>'', ''resume <sid>'', ''pick up <sid>'', ''continue session <sid>'', ''where were we in <sid>''. Engine: utils/session_resume.py. Not RS (that PREPARES a restart); this is the other end.'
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

# session-resume (KO): "kick off: <session id>"

> Not shipped in this pack: `utils/session_resume.py`. It is optional tooling you bring yourself; docs/DEPENDENCIES.md says what it does and which parts are public. Until you add it, follow the steps by hand.

The receiving end of RS / CL / EOS. RS writes a start prompt; KO picks a session up by id,
names the tab, reads the handoff and gets moving. Workflow: `workflows/session-resume.md`.

## Steps (execute in order; TODO list required)
1. **Brief**: `python3 utils/session_resume.py <sid>` (accepts `kick off: <sid>` too; `--json`
   for fields). Never `grep -r` over `~/.kiro` (times out). If it says *not on this host*, it
   prints the index row: offer `python3 utils/session_archive.py fork <sid> --to laptop` (or
   `--to <remote-host>`) and stop until the user says go.
2. **Name the tab**: `python3 utils/session_resume.py <sid> --apply-title` (pins the brief's
   tab name via `session_title.set_override`). Precedence: the user's latest "name tab X" ask >
   short v2 title label > derived auto title. Confirm one line: `🏷️ Title: <name>`. Also call
   `update_session_information(title=<name>)` when that tool is available.
3. **Read the handoff**: read EVERY `OK` file under *Handoff files* (start prompt first, then the
   plan it points at). If none is cited, check `ls -t tmp/start-prompt-*` for one whose slug
   matches the session's topic, and the *Notes stamped with this session*. A `MISSING` file is a
   finding, not a reason to guess.
4. **Check against live state** (Brain Trust Rule: a handoff is cached state):
   - Commits marked `NOT on remote` -> say so; push only with the user's OK.
   - Handoffs with `changed since` -> another session moved the work; read those commits and
     say who/what superseded the plan before acting.
   - `Last ask answered: NO` -> the final ask never ran; offer to run it first.
   - `Pending todo items` -> list them; they are unfinished steps.
   - `git status --short` for files the handoff names (other sessions may own the dirty tree).
5. **Summarise** in under ~12 lines: what the session was, where it stopped, what is verified
   vs stale, the next step, open decisions (with the handoff's recommendation).
6. **Decide**:
   - Handoff has a clear next step and NO open decision blocks it -> start it now (normal
     autonomy rules: local work yes, deploys / sends / AWS writes still need approval).
   - An open decision blocks the next step (e.g. "pick A/B/C") -> ask ONLY those targeted
     questions (numbered, each with the handoff's recommendation), then wait.
   - No handoff found -> ask 1-3 targeted questions built from the last asks + final summary.
7. Mark the start prompt consumed only when the work it describes is done (RS/EOS convention).

## Gotchas
- A session can exist in BOTH layouts; the tool reads both. V3 Reasoning is encrypted ("...");
  the last `Say` message is the real summary.
- The newest `tmp/start-prompt-*` is often ANOTHER tab's. Use the one this session cited.
- Commit hashes from another repo are skipped (not found locally), not reported as missing.

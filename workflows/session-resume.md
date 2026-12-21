---
date: 2026-11-09
type: workflow
acronym: KO
aliases:
- kick off
- kickoff
- 'kick off: <sid>'
- KO <sid>
- resume session
- resume <sid>
- pick up session
- continue session
- where were we in session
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
description: 'Resume a previous session by id: read its handoff, sanity-check against git, continue or ask.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Session Resume (KO): "kick off: <session id>"

> Not shipped in this pack: `utils/session_resume.py`. It is optional tooling you bring yourself; docs/DEPENDENCIES.md says what it does and which parts are public. Until you add it, follow the steps by hand.

Resume a previous Kiro session in a new tab, by id. The counterpart of [[restart|RS]] /
compact-protocol (CL) / EOS (`end-of-session`): those write the handoff, KO consumes it.
Skill (steps + gotchas): `.kiro/skills/session-resume/SKILL.md`. Engine: `utils/session_resume.py`.

## Triggers
`kick off: <sid>` · `KO <sid>` · `resume session <sid>` · `resume <sid>` · `pick up <sid>` ·
`continue session <sid>`. A bare `sess_...` id with "resume"/"pick up" also routes here.
NOT the same as RS ("restart" = prepare to stop) or SOS (new day, no specific session).

## Steps
1. `python3 utils/session_resume.py <sid>` -> brief (tab name, final status, last asks, handoff
   files, commits cited + pushed?, notes stamped with the session).
2. `python3 utils/session_resume.py <sid> --apply-title` -> tab named; confirm `🏷️ Title: X`.
3. Read the cited start prompt, then the plan it references.
4. Live check: unpushed commits, handoffs changed since the session ended, unanswered last ask,
   pending todo items, dirty files the handoff names.
5. Summarise (short): where we were, verified vs stale, next step, open decisions.
6. Start the next step if nothing blocks it; otherwise ask only the blocking, targeted questions
   (numbered, with the handoff's recommendation).

## Not on this host
The brief prints the session-index row. Offer `python3 utils/session_archive.py fork <sid> --to <host>`
and wait for a go (it copies the session; the original keeps running).

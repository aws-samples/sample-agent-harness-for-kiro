---
date: 2026-03-24
type: workflow
acronym: EOS
aliases:
- end session
- wrap up
- snapshot
tags:
- type/workflow
- status/active
agents:
  primary: zeus
  pipeline:
  - zeus
pii: none
tier: session
needs:
- ticketing
- chat
- mail-calendar
description: 'End of session: write the session note, commit your own files, review pending lessons, carry open commitments forward, leave a start prompt.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# End of Session (EOS)

## Trigger
"EOS", "end session", "wrap up" or "snapshot".

Run this before you stop for the day. zeus (orchestrator) leaves a session note, your work
committed, and a start prompt the next session can pick up. Target time: about ten minutes.

## Rules for the whole run
- Create a TODO list with every step below. Mark each step done as you finish it, or N/A with the reason. The TODO list is the proof the workflow ran.
- Commit only files this session created or changed, and only after the user says "do it".
- Any mail or chat message you propose is shown in chat and goes out only after the user says
  "send it". Task changes wait for "do it".
- Claim nothing you did not check. "Pushed" means you saw the remote match, not that the command
  ran.

## Steps

### 1. List what happened
Build the session's record from evidence. The session start is the time this session began
(the first commit or note of the session, or the time you were started). If you cannot tell,
use today 00:00.

```bash
git log --oneline --since="<session start>"; git status --short
```

Add what left no commit: drafts, decisions made in chat, new brain notes. Split the list into
done and still open, with a one-line next step for each open item.

### 2. Check open commitments
Look back through this session for promises: "I'll send that", "follow up Thursday", "add a
task for it". For each one, check whether it already exists in the ticketing connector. If not,
propose a task with a title, a due date and one line of context. Write the proposed list to
`tmp/proposed-tasks.md` and run `python3 utils/date_linter.py < tmp/proposed-tasks.md`. Fix any
weekday it flags. Show the list and wait. Create or update tasks only after the user says
"do it" for each one.

For tasks this session finished, show the evidence (commit, sent mail, closed thread) and ask
before you mark them done.

### 3. Pending lessons
If the learning loop is on, turn this session's observations into candidates:

```bash
python3 -m learning.loop analyze
python3 -m learning.loop promote
```

The second command is a dry run. For each candidate it prints an id, the proposed rule and what
the loop's scoring gate suggests: reinforce an existing rule it nearly duplicates, accept it as
a new rule, reject it, or hold it because the rule file is full (see `learning/README.md`). The
suggestion is advice. Apply only the ids the user approves:

```bash
python3 -m learning.loop promote --apply --approve <id>
```

Unreviewed candidates stay queued, and `morning-briefing` shows the count next time. A
lesson the loop cannot see (a correction from the user, a wrong assumption) goes in an inbox
note following [[inbox-note-standard]]: the lesson only, no names, IDs or incident detail. If
the loop is off, mark the commands N/A.

### 4. Write the session note
Create `brain/reports/sessions/YYYY-MM-DD-session-summary.md` (create the folder if it is
missing) using the shape in [[session-summary]]. Full frontmatter up front (`date`,
`type: session-summary`, `pii`, `tags`), then:
1. What we worked on, in one or two lines.
2. Accomplished, numbered, each with its evidence (commit hash, file path).
3. Still open, numbered, each with its next step.
4. Provenance: source, time written, freshness.

Set `pii: none` unless the note names people or organisations. If it does, use `pii: low` or
`pii: high`, which keeps it out of git and search. Run the slop linter on the note and fix
anything it reports:

```bash
python3 utils/slop_linter.py brain/reports/sessions/<file>.md --density
```

### 5. Commit your own files
1. Run `git status` and list the files this session touched. Leave other files alone. Another
   session or the user may be working on them.
2. If you added a script under `utils/`, check it is wired to a real caller:
   `python3 utils/orphan_detector.py utils/<new_file>.py`. If you added or changed a hook, run
   `python3 utils/wiring_verifier.py`. Report any orphan as "not done yet".
3. Show the proposed commit: files and message (`type(scope): what changed`). Wait for
   "do it".
4. Stage by name and commit with an explicit path list, so nothing already staged slips in:

   ```bash
   git add <file1> <file2>
   git diff --cached --stat
   git commit -m "<message>" -- <file1> <file2>
   ```

   The commit gate hook scans the staged files for secrets and blocks the commit if it finds
   any. Fix the file. Do not bypass the hook.
5. If the user wants it pushed, push the branch and confirm the remote matches:
   `git ls-remote <remote> <branch>` against `git rev-parse HEAD`. "Everything up-to-date" is
   not proof.

### 6. Write the start prompt
If any work is unfinished, write `tmp/start-prompt.md` so a fresh session can pick it up with no
other context:

```markdown
---
generated: <ISO timestamp>
---
# Resume: <one-line task name>

## What I was doing
## Source materials (read first)
## Decisions already made
## Next concrete step
## Open questions or blockers
```

Use real file paths and commands. A blank section or a leftover `<...>` makes the prompt
useless. Search the file for `<` and empty headings, then run
`python3 utils/slop_linter.py tmp/start-prompt.md --density`, which also warns on other unfilled
template blanks such as `[Your Name]`. If everything is finished, write no start prompt and say
so.

### 7. Final summary
Print this after step 6. Step 8 then checks it:

```
## EOS summary
Accomplished: <n> items (see the session note)
Open: <n> items, next step for each
Committed: <hash> <message>   (or: nothing committed, with the reason)
Pushed: verified | not pushed | failed
Lessons: <n> approved, <n> queued, or loop off
Start prompt: tmp/start-prompt.md | none needed
```

### 8. Verify
1. Every TODO item is done or N/A with a reason.
2. `git status` shows none of this session's files left uncommitted, unless the user chose to
   keep them out.
3. If you pushed, the remote hash matches local HEAD.
4. The session note and start prompt pass the slop linter, and the proposed tasks passed the
   date linter.
5. Nothing was sent, posted or changed in a tracker without the user's "send it" or "do it".

## Output
- `brain/reports/sessions/YYYY-MM-DD-session-summary.md`
- One commit of this session's files (if approved)
- `tmp/start-prompt.md` (if work is unfinished)
- The EOS summary in chat

## Related
`morning-briefing` reads the start prompt and session note this workflow writes. The
`session-persist` Stop hook also writes `tmp/session-recovery.json` at the end of each turn.

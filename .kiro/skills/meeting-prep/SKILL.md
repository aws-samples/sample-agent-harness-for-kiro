---
name: meeting-prep
description: 'Prepare for a meeting. Use when: ''prep for meeting'', ''meeting prep'', ''MP'', ''prep for [name]''. Searches brain, people cards, OneNote, the docs store for context.'
metadata:
  agent: hermes
  pipeline: hermes
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# MP: Meeting Prep

## Execution
1. Read and execute `prompts/mp.md` (base prompt)
2. Read and execute `references/meeting-prep.md` (the harness additions)
3. If a signal log exists for the meeting's account, read
   `knowledgebases/signals/{account}.signals.md` for pre-gathered recent activity
   (an optional log you maintain). Treat it as a derived read-model, not
   source of truth.


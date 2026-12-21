---
name: end-of-session
description: 'End of session wrap-up. Use when: ''EOS'', ''end session'', ''wrap up'', ''snapshot''. Writes the session note, commits your own files after a yes, reviews pending lessons and leaves a start prompt.'
metadata:
  agent: zeus
  pipeline: zeus
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# EOS: End of Session

Closes a work session. It lists what was done and what is still open, proposes tasks for
promises you made, shows pending learning-loop candidates for approval, writes a session note
to the brain, commits only this session's files once you agree, and writes a start prompt so
the next session can resume without you explaining anything.

Use it before you stop for the day or close a long session.

Follow references/end-of-session.md step by step.

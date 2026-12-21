<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->
# humanizer (install from upstream)

The `sappho` reviewer and the Polish Loop use a humanizer skill: a catalogue of AI-writing tells
and how to rewrite them, based on Wikipedia's public "Signs of AI writing" guidance. The author
uses the humanizer skill by Siqi Chen:

- Upstream: https://github.com/blader/humanizer (MIT; keep its LICENSE)

This pack does not redistribute that skill. Install it from upstream into
`.kiro/skills/humanizer/` (or your global skills folder) and keep its LICENSE file next to it.
`sappho` works without it (its prompt carries the scoring rubric), but the skill gives it the full
pattern list. See `THIRD_PARTY.md`.

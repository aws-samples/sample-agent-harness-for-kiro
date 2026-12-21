<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->
# defuddle (attribution placeholder)

The harness uses a small skill that tells the agent to read web pages through the Defuddle
CLI (`defuddle parse <url> --md`) instead of a raw fetch, to cut navigation and clutter and
save tokens.

The original skill file did not carry a licence or author header, so this pack does not ship
its text. Before adding it back:

1. Find the upstream source (Defuddle itself, MIT: https://github.com/kepano/defuddle ; a
   matching skill may exist in https://github.com/obsidianmd/obsidian-skills, MIT).
2. Confirm its licence and copy its LICENSE beside the skill.
3. Record it in `THIRD_PARTY.md`.

Until then, install the CLI pinned to a version you have tested (`npm install -g defuddle@<version>`; 0.19.6 was the latest on 2026-11-12) and write your own one-paragraph skill.

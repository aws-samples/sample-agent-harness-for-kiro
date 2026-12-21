---
name: presentation-builder
description: 'Build a slide deck. Use when: ''PP'', ''build a deck'', ''create slides'', ''make a presentation''. Brief, outline with an approval gate, build as PowerPoint (python-pptx) or a plain HTML deck, Polish Loop review, verify.'
metadata:
  agent: athena
  pipeline: athena -> aletheia -> apelles -> themis
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# PP: Presentation Builder

Use this skill when the user wants a slide deck. Collect a short brief, then write an outline
with one headline per slide and get the user's approval before building anything. Build the
deck as PowerPoint with a small python-pptx script, or as a single self-contained HTML file.
Run it through the Polish Loop before the user sees it, then check text, dates and links.
Sharing the deck is draft-first.

Follow references/presentation-builder.md step by step.

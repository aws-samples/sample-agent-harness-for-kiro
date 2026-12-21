---
name: blog-process
description: 'Blog post from idea to publish. Use when: ''BL'', ''blog'', ''write a blog'', ''blog post'', ''start blogging''. Outline approval, draft with marked gaps for real stories, Polish Loop review, fact-check with a claim table, figures with alt text, a companion code repo, ASH, threat model and secret scans, and your company''s open-source and content review before publishing.'
metadata:
  agent: calliope
  pipeline: calliope -> zeus (Polish Loop) -> aletheia -> apelles -> hoplite -> daimon
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# BL: Blog Process

Walks a post from a one-line idea to a published article, and its sample code to a public repo.
The agents outline, draft, review, fact-check and scan. The human approves the outline, writes
the real stories, and makes every publish decision. Nothing posts or goes public without an
explicit yes.

Use it for any technical blog post, especially one that ships code.

Follow `references/blog-process.md` step by step.

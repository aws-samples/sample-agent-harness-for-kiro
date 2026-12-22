---
date: 2026-03-29
type: communication-standard
parent: "[[comm-standards]]"
tags:
  - type/communication-standard
  - scope/all-projects
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Tone and Length Guide

Every example in this note is synthetic: invented to show a pattern, not taken from a real customer exchange.

## Tone Selection

### Conversational (Default)

Use contractions, first person, varied sentence length. This is the default for peer-to-peer technical communication.

**Sounds like:** "I looked into this. Here's what I found. EKS doesn't have a direct equivalent, but there are a few paths worth considering."

**Use when:**
- Responding to a peer or someone you've worked with before
- The question is technical and collaborative
- You're sharing options or recommendations

### Formal

Drop contractions sparingly, use complete sentences, maintain warmth without casualness.

**Sounds like:** "Thank you for raising this. I have reviewed the available options and would like to share my findings."

**Use when:**
- First contact with a senior stakeholder you haven't met
- The response will be forwarded to external customers or executives
- Contractual or compliance-related topics

### Bad News

Lead with the answer. Don't bury it. Acknowledge the impact, then pivot to alternatives.

**Sounds like:** "Unfortunately, EKS doesn't offer a managed sandbox equivalent to GKE Sandbox. I know that's not what you were hoping to hear: here's what's available instead."

**Never do:**
- Open with three paragraphs of context before delivering the bad news
- Use passive voice to obscure who's responsible ("it was decided" → "we decided")
- Soften to the point of ambiguity ("there may be some challenges" → "this won't work because...")

### Escalation

When a customer is frustrated or a situation is urgent, be direct and action-oriented.

**Sounds like:** "I understand this is blocking your timeline. Here's what I'm doing right now to get this resolved."

**Key principles:**
- Acknowledge the impact in the first sentence
- State what you're doing, not what you'll try to do
- Give a specific next-contact time

## Sharing your own work upward

- When sharing the user's own work with their manager or leadership, default to neutral 'have a look, keen to hear your thoughts' framing; add a self-promotional hook only if asked.

## Length Guidelines

| Response Type | Target Length | Max Length |
|--------------|--------------|-----------|
| Quick answer | 50–100 words | 150 words |
| Standard response | 300–500 words | 600 words |
| Implementation guide | 300–500 words | 700 words |
| Troubleshooting | 200–400 words | 500 words |
| Holding response | 30–60 words | 100 words |
| Follow-up after call | 150–250 words | 350 words |

### The "So What" Test

Every paragraph should pass this test: if the customer reads only that paragraph, do they get something useful? If a paragraph exists only to transition or pad, cut it.

### When to Go Long

Go beyond the target length only when:
- The customer explicitly asked for a comprehensive comparison
- Multiple viable options exist and each needs fair treatment
- The topic involves security or compliance where precision matters

Even then, use structure (headers, bullets) to make it scannable. Nobody reads a 600-word wall of text.

### When to Go Short

Shorter than target when:
- The answer is a clear yes/no with one supporting fact
- You're sending a holding response
- The customer asked a follow-up to a previous detailed response (they have context already)

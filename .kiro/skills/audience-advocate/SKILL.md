---
name: audience-advocate
description: 'Read content as its actual recipient and score whether their questions are answered. Use when: ''audience review'', ''read this as the customer'', ''reader advocate'', ''will this land'', or as the echo stage in the Polish Loop. Scores value-in-30s / questions-answered / relevance / trust / CTA-clarity 1-5.'
metadata:
  agent: echo
  pipeline: echo
  aliases:
  - audience review
  - read this as the customer
  - reader advocate
  - will this land
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Audience Advocate

Run by **echo**: the reader's voice in the room.

## When to Use
- Customer-facing and leadership artifacts where reader reaction is the risk
- As the audience reviewer inside the Polish Loop (add-on to CUSTOMER-EXTERNAL / DEEP)

## What it does
Puts on the recipient's persona (a customer architect, a busy senior leader, a compliance officer, a teammate),
reads the piece cold as they would, and lists their **unanswered questions**.

## Scores (1-5 whole points)
| Dimension | Checks |
|-----------|--------|
| Value in 30s | reader knows "what's in it for me" fast |
| Questions answered | pre-empts the reader's obvious questions |
| Relevance | speaks to their priorities, not author-centric |
| Trust | they'd believe it and act |
| CTA clarity | they know exactly what to do next |

## Output
Score-contract JSON (`reviewer: echo`, 5 dims, findings with concrete `fix` + `fingerprint`),
plus an explicit "unanswered questions" list.

## Rules
- Stay in the reader's chair, not sentence craft (aristarchus), facts (aletheia), or author
  growth signaling (chiron). Ground reactions in the known audience. Whole-point scores.

## Related
- `polish-loop` · people cards · org-context · industry personas (communication standards)

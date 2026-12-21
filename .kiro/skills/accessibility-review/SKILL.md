---
name: accessibility-review
description: 'Accessibility, plain-language, and inclusive-language review. Use when: ''accessibility review'', ''a11y check'', ''plain language'', ''inclusive language check'', or as the pistis stage in the Polish Loop. Scores reading level/plain-language/inclusive-terms/acronym-hygiene/accessibility 1-5.'
metadata:
  agent: pistis
  pipeline: pistis
  aliases:
  - accessibility review
  - a11y check
  - plain language
  - inclusive language check
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Accessibility Review

Run by **pistis** (good-faith, honest-dealing reviewer).

## When to Use
- Customer-facing, public (blog/LinkedIn), and visual (deck/web report) content
- As the accessibility reviewer inside the Polish Loop (CUSTOMER-EXTERNAL / WEB-REPORT templates)

## Scores (1-5 whole points)
| Dimension | Checks |
|-----------|--------|
| Reading level fit | matches audience; jargon defined on first use |
| Plain language | short sentences, active voice, concrete |
| Inclusive language | no denylisted terms (master/slave, whitelist/blacklist, etc.) |
| Acronym hygiene | every acronym expanded on first use |
| Accessibility | alt-text, descriptive links, heading structure, contrast (visual) |

Inclusive denylist + replacements per inclusive-language guidance (your org's list) and
`communication-standards/04_anti_patterns.md`.

## Output
Score-contract JSON (`reviewer: pistis`, 5 dims, findings with concrete `fix` + `fingerprint`).

## Rules
- Match reading level to the ACTUAL audience: don't dumb down expert content. Whole-point scores.
- Note contrast issues but defer the formal WCAG call; aesthetics are apelles's lane.

## Related
- `polish-loop` · `brain/knowledgebases/communication/`

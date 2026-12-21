---
name: narrative-writing
description: 'Write and review narrative documents: one-pagers, six-page narratives, PR/FAQs (Working Backwards), design docs and blog posts. Use when: ''narrative'', ''six-pager'', ''one-pager'', ''PRFAQ'', ''working backwards'', ''narrative review'', ''tighten this doc''. Covers voice, sentence-level clarity, weasel words, data with context, document structure and a review checklist. Pair with copyedit and humanizer.'
metadata:
  agent: calliope
  pipeline: calliope (draft) -> aristarchus (copyedit) -> sappho (humanizer) -> themis (exec gate)
  pii: none
  connectors: []
  sources:
  - "Working Backwards (Bryar and Carr, 2021), public book"
  - "plainlanguage.gov Federal Plain Language Guidelines (public)"
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Narrative writing

A narrative replaces slides with prose the reader studies before discussion. It forces
complete thoughts: claims, reasons, evidence and the decision you want.

## 1. Before you write
1. **Reader**: who decides, what do they already know, what will they do after reading?
2. **Ask**: write the one sentence you want the reader to agree with. If you cannot, stop.
3. **Customer**: for product work, answer the five customer questions first: who is the
   customer, what is the problem or opportunity, what is the most important benefit, how do you
   know what they need, and what does the experience look like.

## 2. Voice and sentences
- Lead with the answer, then the reasons.
- Active voice with a named actor: "The team will migrate the database", not "The database will be migrated".
- One idea per sentence; aim for 25 words or fewer.
- Prefer simple, specific words: "use" over "utilize", "about 40%" over "a significant portion".
- Cut qualifiers that add no information ("very", "really", "quite", "basically").
- Define every acronym on first use. If the reader would not say it, do not write it.
- Positive form: say what is, not only what is not.

## 3. Weasel words (replace with data or a named source)
Replace vague quantity, certainty and authority with numbers, dates and names:

| # | Weasel | Replace with |
|---|--------|--------------|
| 1 | many, most, some, several | a number or a percentage with its base |
| 2 | significantly, substantially | the measured change and its unit |
| 3 | soon, in the near future | a date or a milestone |
| 4 | it is believed, experts say | who said it, where, when |
| 5 | should, could, might (for commitments) | will, by when, who owns it |
| 6 | best-in-class, world-class | the comparison and the evidence |

## 4. Data with context
Every number needs a comparison and a direction: "Latency fell from 420 ms to 180 ms (p95, March to
May), below the 250 ms target." State the source, the period and the unit. Round to what the decision
needs. Never present a number the reader cannot check.

## 5. Structure
- **One-pager**: context (2-3 sentences), problem, proposal, evidence, risks, the ask.
- **Six-page narrative**: introduction and ask; context and tenets; current state with data;
  proposal and alternatives considered; plan, milestones and owners; risks and mitigations;
  appendix with FAQ and data. Keep the body to six pages; the appendix is optional reading.
- **PR/FAQ (Working Backwards)**: a one-page press release written as if the product launched
  (headline, sub-heading, problem, solution, a customer quote, how to start), then external FAQs
  (customer questions) and internal FAQs (cost, risks, dependencies, what you are not doing).
- **Design doc**: goals and non-goals, constraints, options with trade-offs, decision, rollout, tests.
- **Blog post**: problem in the first paragraph, what the reader will be able to do, steps with
  working code, clean-up, and what to read next.

## 6. Tables and charts
- A table must answer a question; title it with that answer.
- Number the first column so rows can be referenced.
- Pick the chart for the relationship: change over time (line), comparison (bar), part of a
  whole (stacked bar), distribution (histogram). Label axes with units; start bars at zero.

## 7. Accessibility and layout
- Headings that state the point, not just the topic.
- White space between sections; no walls of bold.
- Do not rely on colour alone; add text labels. Provide alt text for every figure.

## 8. Review checklist
1. Is the ask in the first paragraph?
2. Does every claim have a number, a date or a named source?
3. Are alternatives and the reasons for rejecting them stated?
4. Are risks named with owners and mitigations?
5. Are all acronyms defined, all weasel words replaced?
6. Would the reader reach the same decision without the meeting?
7. Has the draft passed copyedit and humanizer, and is the exec-gate score shown before and after?

## 9. Anti-patterns
- Burying the ask in the last section.
- A list of activities instead of outcomes.
- Adjectives in place of data.
- Hiding bad news; state the problem, its size and what you are doing about it.
- An appendix that carries the argument the body should make.

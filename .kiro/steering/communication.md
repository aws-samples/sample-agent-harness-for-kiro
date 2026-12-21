---
inclusion: always
type: steering
pii: none
tags:
  - type/steering
  - topic/writing
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Communication standards

Applies to every draft the harness writes for a person: mail, chat, documents, reports, decks.
Skills that carry the detail: `narrative-writing`, `copyedit`, `humanizer`, `accessibility-review`,
`audience-advocate`, `communication-gate`.

## 1. Lead with the answer
- First sentence: the answer, the decision or the ask. Context comes after.
- One message, one purpose. If there are two asks, number them.
- Write for the reader you have: what do they already know, what will they do next?
- Why: the reader acts on the first lines; everything else is support.

## 2. Plain language
- Short sentences (aim for 25 words or fewer), active voice, a named actor.
- Common words over formal ones: "use" not "utilize", "help" not "facilitate", "start" not "commence".
- Define every acronym on first use. Drop internal codenames for external readers.
- Specific beats vague: numbers with units, dates with day names (verified), names with roles.
- Positive form: say what is, then what is not.
- Accessibility: descriptive link text, alt text on images, no meaning carried by colour alone,
  headings that state the point.
- Why: plain writing is faster to read and harder to misread.

## 3. Anti-slop (AI-tell) list
Remove these before any draft is shown. The `humanizer` skill has the full catalogue with
before/after examples.

| # | Pattern | Fix |
|---|---------|-----|
| 1 | "Not X, but Y" contrasts that only add weight | State Y |
| 2 | One-line closers that repeat the point | Delete |
| 3 | Staged openers ("Here's the thing:", "Let's dive in") | Start with the content |
| 4 | Forced triads (three adjectives, three clauses) | Keep what is true |
| 5 | Dashes everywhere | Commas, full stops or parentheses |
| 6 | Inflation ("pivotal", "game-changing", "robust", "seamless") | The measured fact |
| 7 | Borrowed authority ("experts agree") | Name the source or cut the claim |
| 8 | Sales language in technical writing | Describe what it does |
| 9 | Bold labels on every line, title case everywhere | Format only what needs it |
| 10 | Filler and hedges stacked on one claim | One qualifier, only if the doubt is real |
| 11 | Chat leftovers ("I hope this helps", "Great question") | Delete |
| 12 | Re-explaining what the reader already knows | Lead with the new part |

The deterministic slop linter (`utils/slop_linter.py`) checks a subset of these plus dash and
semicolon density. Run it by hand before you send (no hook calls it); it is a check, not a substitute for reading the draft.

## 4. Weasel words
Replace vague quantity, certainty and authority with data: "many" -> a number; "significantly"
-> the measured change; "soon" -> a date; "should" (for a commitment) -> "will, by <date>, <owner>".

## 5. Facts and sources
- No fabricated experience: never claim you did, saw or used something you did not.
- Cite the source for every product fact; read it before you draft.
- Perishable claims (availability, regions, prices, limits, feature status) are verified live
  before they go out.
- Negative claims are hedged: "I could not find", never "there is no".
- Figures from a meeting transcript are marked `[UNVERIFIED]` until an attendee confirms them.

## 6. Tone by channel

| # | Channel | Length | Tone |
|---|---------|--------|------|
| 1 | Chat DM | 1-4 lines | direct, friendly |
| 2 | Chat channel post | short, structured when it has data | neutral, scannable |
| 3 | Internal mail | answer + 3-5 short paragraphs | professional |
| 4 | Customer mail | answer + context + next step | formal, warm, no internal jargon |
| 5 | Executive summary | one screen | formal, numbers first |

## 7. Before anything leaves
1. Run the communication gate for customer-facing content (fact check, style review, executive
   gate) and show the BEFORE/AFTER scores.
2. Verify every date and day name with a tool.
3. Check the recipients and the destination (a group conversation, not N separate DMs).
4. Present the draft. Send only on an explicit "send it" (see core rules, section 7).

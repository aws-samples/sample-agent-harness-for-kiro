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

# Response Type Variants

Not every customer question needs the same treatment. Match the response format to the question type.

## Quick Decision

| Question Type | Length | Research Needed | Table/Framework | Template |
|--------------|--------|-----------------|-----------------|----------|
| Factual ("Does X support Y?") | 3–5 sentences | Verify one claim | No | Quick Answer |
| Comparison ("What's the AWS equivalent of X?") | 400–600 words | Full research | Yes | Full Template |
| Discovery ("Investigate X integration with Y") | 500–700 words + refs | Full research + multi-platform | Yes + references | Discovery Response |
| Implementation ("How do I set up X?") | 300–500 words | Docs + walkthrough | Optional | Implementation Guide |
| Troubleshooting ("X is broken") | 200–400 words | Targeted search | No | Troubleshooting |
| Holding ("I need time to research") | 3–5 sentences | None yet | No | Holding Response |
| Follow-up after call | 200–300 words | Summarize discussion | Optional | Follow-Up |

## Templates

### Quick Answer

For simple factual questions with a clear yes/no/number answer.

```
Hi {NAME},

{Direct answer in one sentence.}

{One paragraph of supporting context with source citation.}

Reference: {URL}

Let me know if you need more detail.

Best,
{YOUR_NAME}
```

**When to use:** Customer asks a specific factual question. The answer exists in documentation. No comparison or decision-making needed.

### Full Template (Default)

Use the full structure from [[01_communication_rules]] Rule 7 (opening, decision framework, options, evidence, next step, closing). This is the default for comparison questions, architecture questions, and any question requiring research across multiple options.

### Discovery Response

For investigation results where you're proposing a deeper session. Common when a customer asks a broad question spanning multiple platforms or vendors and you've researched the landscape.

```
Hi {NAME},

{Direct answer: can this be done? + honest process description.}

{1-2 paragraphs of key findings: what each platform offers, where the
gaps are, what's causing the friction.}

{Comparison table: approaches evaluated against customer's requirements.
Each approach name includes [N] citation numbers.}

{Flowing paragraphs for each approach with bold names, inline citations,
technology provenance, and honest assessment of trade-offs.}

{For broader integration needs: additional AWS services with citations.}

{Propose next step: specific session duration + purpose. List what you
need from the customer beforehand.}

Best,
{YOUR_NAME}

## References

[1] Source title (authority level, date)
URL

[2] ...
```

**Supplementary material** (separate page in .docx, or below a divider in email):

```
## Questions for the Deep Dive Session

1. **Topic**: Specific question with context for why it matters.
2. **Topic**: ...
```

**When to use:** Customer asks a broad question requiring research across multiple platforms/vendors. You've investigated and want to present findings + propose going deeper together. The response needs to stand alone as a shareable document.

**Target length:** 500–700 words (email body) + references + questions appendix.

**Key differences from Full Template:**
- Includes a numbered reference section (not just inline URLs)
- Includes supplementary material (pre-read questions for a follow-up session)
- Designed to be converted to .docx for sharing
- Table citations map to reference numbers, not just bold names

### Implementation Guide

For "how do I do X" questions.

```
Hi {NAME},

{Brief confirmation that this is possible + any prerequisites.}

{Step-by-step approach or recommended path, with links to official documentation/walkthroughs.}

{Key gotchas or common mistakes to watch for.}

Reference: {URLs}

Happy to walk through this in more detail if needed.

Best,
{YOUR_NAME}
```

**When to use:** Customer knows what they want to do, needs guidance on how. Focus on actionable steps, not comparison of alternatives.

### Troubleshooting

For "X is broken" or "X isn't working as expected" questions.

```
Hi {NAME},

{Acknowledge the issue. State what you've found or what the likely cause is.}

{Recommended diagnostic steps or fix, with documentation references.}

{If you can't diagnose remotely: suggest a call or ask for specific logs/config.}

Best,
{YOUR_NAME}
```

**When to use:** Customer reports a problem. Focus on resolution, not education. Be direct about what you know and don't know.

### Holding Response

For when you need time to research properly.

```
Hi {NAME},

Thanks for the question. I want to give you a thorough answer, so I'm going to research this and get back to you by {DATE/TIME}.

I've CC'd {EXPERTS} who may have direct experience with this.

Best,
{YOUR_NAME}
```

**When to use:** The question requires significant research. Better to send a holding response within hours than a rushed answer. Always include a specific follow-up date.

### Follow-Up After Call

For summarizing a discussion and confirming next steps.

```
Hi {NAME},

Thanks for the call. Here's a summary of what we discussed and the agreed next steps:

{2–4 bullet points summarizing key decisions or findings from the call.}

**Next steps:**
- {Action item 1: owner, deadline}
- {Action item 2: owner, deadline}

Let me know if I've missed anything.

Best,
{YOUR_NAME}
```

**When to use:** After any customer call. Confirms shared understanding and creates an audit trail. Send within 2 hours of the call.

## Choosing the Right Type

Ask yourself:
1. **Can I answer in 3 sentences?** → Quick Answer
2. **Does the customer need to choose between options?** → Full Template
3. **Did I research across multiple platforms/vendors and want to propose a session?** → Discovery Response
4. **Does the customer know what they want but needs how-to?** → Implementation Guide
5. **Is something broken?** → Troubleshooting
6. **Do I need more time?** → Holding Response (send immediately, research later)
7. **Did we just have a call?** → Follow-Up

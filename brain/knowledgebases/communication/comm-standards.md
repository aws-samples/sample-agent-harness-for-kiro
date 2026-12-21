---
date: 2026-04-05
modified: 2026-11-03
type: reference
tags:
  - type/reference
  - scope/communication
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Communication Standards: Quick Reference

Consolidated from the numbered docs in `brain/knowledgebases/communication/`. This file is the agent-facing
quick reference. For full details, read the source docs.

## 10 Rules (from 01_communication_rules.md)

1. **Honesty**: never fabricate experience, credentials, or claims
2. **Attribution**: every claim needs a source; use [N] citations
3. **Clarity**: define acronyms, use active voice, be specific
4. **Tone**: conversational default, varied sentence structure, contractions OK
5. **Conciseness**: answer leads, no filler, "so what" test on every paragraph
6. **Accuracy**: answer the core question, state limitations explicitly
7. **Structure**: context → answer → next steps (for email)
8. **Review**: run pre-send checklist on ALL outputs, no exceptions
9. **Negative Claims**: multi-source verification, epistemic hedging ("we found no evidence" not "it doesn't exist")
10. **Brain Trust**: verify perishable claims against live sources before citing

## Pre-Send Checklist (from 03_pre_send_checklist.md)

Before ANY outbound content:
- [ ] Honesty: no fabricated experience or unsubstantiated claims?
- [ ] Attribution: every claim has a source?
- [ ] Clarity: acronyms defined, active voice?
- [ ] Accuracy: core question answered, limitations stated?
- [ ] Brain Trust: perishable claims verified live?
- [ ] Negative Claims: multi-source, hedged language?
- [ ] Tone: varied structure, contractions, no flattery?
- [ ] Conciseness: answer leads, no filler?

## Anti-Patterns (from 04_anti_patterns.md)

Avoid these 9 patterns:
1. Fabricated experience ("In my years working with...")
2. Unsubstantiated popularity claims ("widely adopted", "industry standard")
3. Vague source attribution ("according to sources")
4. Undefined acronyms on first use
5. Technology claims without provenance
6. LLM-style systematic labeling (numbered everything)
7. Parallel structure (every section identical format)
8. Dishonest process description ("I analyzed..." when you didn't)
9. Subjective weasel words ("arguably", "quite", "fairly")

## Response Types (from 07_response_type_variants.md)

| Type | When | Length |
|------|------|--------|
| Quick Answer | Simple factual question | 1-3 sentences |
| Full Template | Standard response | Context → answer → next steps |
| Discovery Response | Need more info | Questions + what you know so far |
| Implementation Guide | How-to request | Steps + code + validation |
| Troubleshooting | Something broken | Diagnosis → fix → prevention |
| Holding Response | Can't answer now | Acknowledge + timeline + what you'll do |
| Follow-Up After Call | Post-meeting | Summary + actions + next steps |

## Tone Guide (from 08_tone_and_length_guide.md)

| Tone | When | Markers |
|------|------|---------|
| **Conversational** (default) | Most emails, Slack | Contractions, varied sentences, direct |
| **Formal** | Exec comms, external docs | No contractions, structured, measured |
| **Bad News** | Delays, issues, blockers | Lead with impact, own it, offer path forward |
| **Escalation** | Needs attention/action | Clear ask, deadline, consequence of inaction |

## Personas

When writing for a technical audience, address one persona explicitly and say what they care
about (for example: an architect cares about availability and latency; an executive about cost
and outcomes; a compliance officer about data residency and regulation). Keep a persona table for
your own domain in a team note.

## Email Structure

```
Subject: [Action/FYI/Decision]: concise topic

Hi {name},

[1 sentence context: why you're writing]

[Core content: answer/update/ask]

[Next steps: who does what by when]

Best,
{your name}
```

## Chat Structure

- **Request**: context → ask → deadline
- **Update**: greeting → update → next steps
- **FYI**: link/info → why it matters → no action needed

## Voice Standard (from 14_voice_standard.md)

Friendly and human, always professional: proper capitalization and punctuation, complete
sentences, no slang; contractions welcome; one or two emoji in chat, none in customer email.
Full note: [[14_voice_standard]].

## Legal guardrails

Your organization's legal and policy rules (roadmap and NDA handling, customer-name use,
guarantee words, compliance wording, accounting language) belong in a register you fill in from
your own counsel: [[legal-guardrails-register]]. The drafter applies it; a warn-only lint can check
the testable rules.

## Related

- [[01_communication_rules]] · [[03_pre_send_checklist]] · [[04_anti_patterns]]
